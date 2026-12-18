"""API cho kiểm duyệt viên và quản trị viên (dùng trong app Android), cùng API tìm kiếm hợp nhất.

Kiểm duyệt viên:
  GET  /api/mod/summary/                      số việc đang chờ
  GET  /api/mod/posts/?status=pending         bài chờ duyệt (kèm liên hệ riêng tư)
  POST /api/mod/posts/{id}/review/            {"action": "approve"|"reject", "note": "..."}
  POST /api/mod/posts/{id}/delete/            {"note": "lý do"} xóa hẳn bài (bài đã duyệt: chỉ quản trị viên)
  Các danh sách nhận thêm ?page=N&date_from=YYYY-MM-DD&date_to=YYYY-MM-DD
  GET  /api/mod/matches/?status=pending       cặp hệ thống gợi ý trùng/liên quan
  GET  /api/mod/matches/{id}/                 so sánh hai bên từng trường
  POST /api/mod/matches/{id}/act/             {"action": "approve"|"approve_notify"|"notify"|"verify"|"reject"|"contact_shared"}
                                               verify: đã xác minh có căn cứ -> gộp hồ sơ (note = căn cứ, bắt buộc)
                                               reject sau khi duyệt/báo: "không khớp" (note bắt buộc, tách hồ sơ, báo lại)
  GET  /api/mod/reports/?status=open          báo cáo vi phạm
  GET  /api/mod/contact-requests/             yêu cầu liên hệ chờ chuyển (thấy liên hệ riêng tư hai bên)
  POST /api/mod/contact-requests/{id}/act/    {"action": "forwarded"|"closed", "note": "..."}
  POST /api/mod/reports/{id}/resolve/         {"action": "hide"|"dismiss"}
  POST /api/mod/records/{id}/verify/          {"status": "verified"|"disputed"|"unverified", "note": "..."}
Quản trị viên:
  GET  /api/mod/matching/                     trạng thái lượt quét so khớp gần nhất, việc chờ quét
  POST /api/mod/matching/                     {"mode": "quick"|"deep"} bắt đầu quét (chạy nền); {"action": "cancel"} dừng
  GET  /api/admin/users/?q=...                tìm người dùng
  POST /api/admin/users/{id}/act/             {"action": "make_moderator"|"remove_moderator"|"lock"|"unlock"}
  POST /api/mod/import/                       multipart file + source: xem trước; dry_run=0: nhập (chạy nền)
  GET  /api/mod/data-jobs/                    trạng thái cập nhật dữ liệu nguồn, số bản ghi mỗi nguồn
  POST /api/mod/data-jobs/                    {"kind": "nguoiduado"|"chinhsachquandoi"} cào lại + nhập; {"action": "cancel"}
Công khai:
  GET  /api/records/  /api/records/{id}/      bản ghi liệt sĩ (không lộ liên hệ người cung cấp)
  GET  /api/search/?q=&source=all|official|community&province=&year=&provider_role=
"""
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from matching.models import MartyrRecord, MatchPair
from matching.presenters import compare_rows, pair_kind, pair_rules, side
from matching.services import (
    ModerationError, approve, log_action, mark_contact_shared, reject, send_notification, verify,
)

from .models import Comment, ContactRequest, Notification, Post, ProviderRole, Report, ReviewStatus
from .notify import notify
from .roles import IsAdmin, IsModerator, role_of, set_moderator
from .search import apply_filters, apply_text_query, query_parts
from .serializers import PostSerializer

User = get_user_model()


def _bad(msg):
    return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)


def _date_range(qs, params, field="created_at"):
    """Lọc theo ngày: ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD (tính theo giờ Việt Nam, gồm cả hai đầu)."""
    from datetime import date
    for key, lookup in (("date_from", "gte"), ("date_to", "lte")):
        v = (params.get(key) or "").strip()
        if not v:
            continue
        try:
            qs = qs.filter(**{f"{field}__date__{lookup}": date.fromisoformat(v)})
        except ValueError:
            pass  # ngày sai định dạng: bỏ qua bộ lọc thay vì báo lỗi
    return qs


# --- Bản ghi liệt sĩ (công khai) ---------------------------------------------
PRIVATE_RAW_KEYS = {"NguoiCungCap_DienThoai", "NguoiCungCap_DiaChi"}


class RecordSerializer(serializers.ModelSerializer):
    source_kind_label = serializers.CharField(source="get_source_kind_display", read_only=True)
    verification_label = serializers.CharField(source="get_verification_display", read_only=True)
    provider_role_label = serializers.SerializerMethodField()
    original = serializers.SerializerMethodField(help_text="Nội dung gốc, đã bỏ liên hệ riêng tư")
    contact_mode = serializers.SerializerMethodField(help_text="link | none (luật D11): không có yêu cầu liên hệ")
    next_steps = serializers.SerializerMethodField()

    class Meta:
        model = MartyrRecord
        exclude = ["search_text", "provider_phone", "provider_address", "raw", "verified_by"]

    def get_provider_role_label(self, obj):
        return ProviderRole(obj.provider_role).label if obj.provider_role in ProviderRole.values else obj.provider_role

    def get_original(self, obj):
        return {k: v for k, v in (obj.raw or {}).items() if k not in PRIVATE_RAW_KEYS}

    def get_contact_mode(self, obj):
        from .contact import record_contact_mode
        return record_contact_mode(obj)

    def get_next_steps(self, obj):
        from .contact import next_steps
        return next_steps(obj)

    other_sources = serializers.SerializerMethodField(
        help_text="Các nguồn khác cùng ghi nhận liệt sĩ này (bản ghi trùng đã gộp hồ sơ, luật D15)")

    filled_from = serializers.SerializerMethodField(
        help_text="Trường được điền thêm từ nguồn khác cùng hồ sơ: {trường: tên nguồn} (bản ghi tổng hợp, luật D15)")

    def get_filled_from(self, obj):
        return {f: v.get("source", "") for f, v in (obj.combined or {}).items()}

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data.pop("combined", None)
        # Bản ghi đại diện hiện thành MỘT bản ghi tổng hợp: trường còn trống lấy từ nguồn khác cùng hồ sơ
        for f, v in (obj.combined or {}).items():
            if f in data and not data[f]:
                data[f] = v.get("value")
        return data

    def get_other_sources(self, obj):
        root_id = obj.merged_into_id or obj.pk
        rows = (MartyrRecord.objects.filter(Q(pk=root_id) | Q(merged_into_id=root_id)).exclude(pk=obj.pk)
                .order_by("pk")[:30])
        return [{"id": r.pk, "source": r.source, "source_kind": r.source_kind,
                 "source_kind_label": r.get_source_kind_display(), "full_name": r.full_name,
                 "birth_year": r.birth_year, "death_year": r.death_year, "hometown": r.hometown,
                 "cemetery": r.cemetery, "grave_location": r.grave_location, "source_url": r.source_url}
                for r in rows]


def collapse_merged(qs, source_kind: str | None = None):
    """Mỗi liệt sĩ hiện MỘT lần (luật D15): ẩn bản ghi đã gộp vào bản ghi đại diện khác. Khi lọc theo loại nguồn,
    chỉ ẩn bản ghi mà bản ghi đại diện của nó cũng thuộc loại đó (còn không thì nó là đại diện trong kết quả lọc)."""
    if source_kind:
        return qs.exclude(merged_into__isnull=False, merged_into__source_kind=source_kind)
    return qs.filter(merged_into__isnull=True)


class ModRecordSerializer(RecordSerializer):
    class Meta(RecordSerializer.Meta):
        exclude = ["search_text", "verified_by"]


def _records_qs(params, collapse_kind: str | None = None, collapse: bool = True):
    qs = MartyrRecord.objects.all()
    if params.get("source_kind"):
        qs = qs.filter(source_kind=params["source_kind"])
        collapse_kind = params["source_kind"]
    if collapse and params.get("all_rows") != "1":  # all_rows=1: xem mọi dòng nguồn, kể cả bản ghi đã gộp
        qs = collapse_merged(qs, collapse_kind)
    if params.get("provider_role"):
        qs = qs.filter(provider_role=params["provider_role"])
    if params.get("verification"):
        qs = qs.filter(verification=params["verification"])
    qs = apply_filters(qs, params)
    q = params.get("q", "")
    parts = query_parts(q)
    qs = apply_text_query(qs, q, "full_name")
    if parts and _looks_like_name(parts[0]):
        # Cụm đầu trông như họ tên: người có ĐÚNG họ tên đó lên đầu; sau đó mới tới bản ghi chỉ khớp ở chỗ khác
        # (tên cha/mẹ/vợ: "lê thị hoa" vẫn tìm ra liệt sĩ có vợ tên Lê Thị Hoa; hoặc "Lê Văn" + quê "Tam Kỳ").
        from django.db.models import Case, IntegerField, Value, When
        from matching.normalize import norm_name
        n = norm_name(parts[0])
        hit = Case(When(Q(match_item__norm_name__startswith=n)
                        | Q(match_item__isnull=True, search_text__startswith=" " + parts[0]), then=Value(0)),
                   default=Value(1), output_field=IntegerField())
        qs = qs.annotate(name_hit=hit).order_by("name_hit", *qs.query.order_by)
    return qs


def _looks_like_name(part: str) -> bool:
    from matching.extract import VN_SURNAMES
    words = part.split()
    return len(words) >= 2 and words[0] in VN_SURNAMES


class RecordViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]

    def get_serializer_class(self):
        return ModRecordSerializer if IsModerator().has_permission(self.request, self) else RecordSerializer

    def get_queryset(self):
        # Xem chi tiết theo id: mọi bản ghi (kể cả đã gộp) vẫn mở được; danh sách thì mỗi liệt sĩ một dòng
        return _records_qs(self.request.query_params, collapse=self.action == "list")

    @action(detail=True, methods=["post"], permission_classes=[IsModerator])
    def verify(self, request, pk=None):
        rec = self.get_object()
        st = request.data.get("status")
        if st not in MartyrRecord.Verification.values:
            return _bad("Trạng thái xác minh không hợp lệ.")
        rec.verification = st
        rec.verified_by = request.user
        rec.verification_note = (request.data.get("note") or "")[:500]
        rec.save(update_fields=["verification", "verified_by", "verification_note", "updated_at"])
        log_action(request.user, "record_verify", rec, status=st, note=rec.verification_note)
        return Response(ModRecordSerializer(rec).data)


# --- Tìm kiếm hợp nhất: bài người dùng cung cấp + bản ghi chính thống --------
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def search(request):
    p = request.query_params
    source = p.get("source", "all")
    try:
        page = max(1, int(p.get("page", 1)))
    except ValueError:
        page = 1
    size = 20
    posts = Post.objects.none()
    records = MartyrRecord.objects.none()
    if source in ("all", "community"):
        posts = Post.objects.filter(review_status=ReviewStatus.APPROVED).exclude(status=Post.Status.HIDDEN)
        if p.get("provider_role"):
            posts = posts.filter(poster_role=p["provider_role"])
        posts = apply_text_query(apply_filters(posts, p, ("birth_year", "death_year", "enlist_year")),
                                 p.get("q", ""), "-created_at").select_related("author__profile")
        posts = posts.annotate(comment_count=Count("comments", filter=Q(comments__is_hidden=False)))
    # Bản ghi nguồn: "official" = cơ quan nhà nước; "community" = website/nhóm tình nguyện tổng hợp
    kind = {"official": MartyrRecord.SourceKind.OFFICIAL, "community": MartyrRecord.SourceKind.COMMUNITY}.get(source)
    records = _records_qs(p, collapse_kind=kind)
    if kind:
        records = records.filter(source_kind=kind)
    n_posts, n_records = posts.count(), records.count()
    start, end = (page - 1) * size, page * size
    results = []
    # Phân trang trên hợp của hai danh sách: bài đăng trước, bản ghi sau
    if start < n_posts:
        for post in posts[start:min(end, n_posts)]:
            results.append({"type": "post", "post": PostSerializer(post, context={"request": request}).data})
    r_start, r_end = max(0, start - n_posts), max(0, end - n_posts)
    if r_end > r_start:
        for rec in records[r_start:r_end]:
            results.append({"type": "record", "record": RecordSerializer(rec).data})
    total = n_posts + n_records
    return Response({
        "count": total, "count_posts": n_posts, "count_records": n_records,
        "next": page + 1 if end < total else None, "results": results,
    })


# --- Quét so khớp theo yêu cầu (quản trị viên) -------------------------------
@api_view(["GET", "POST"])
@permission_classes([IsAdmin])
def matching_run(request):
    """GET: trạng thái lượt quét gần nhất + việc đang chờ. POST {"mode": "quick"|"deep"}: bắt đầu quét."""
    from matching import runner
    if request.method == "GET":
        return Response(runner.status())
    if request.data.get("action") == "cancel":
        return Response(runner.cancel(request.user))
    started, st = runner.start(request.user, request.data.get("mode", "quick"))
    if not started:
        return Response({**st, "detail": "Đang có một lượt quét chạy, vui lòng đợi."}, status=status.HTTP_409_CONFLICT)
    return Response(st, status=status.HTTP_202_ACCEPTED)


# --- Nhập file Excel/CSV (quản trị viên) -------------------------------------
MAX_IMPORT_BYTES = 50 * 1024 * 1024


@api_view(["POST"])
@permission_classes([IsAdmin])
@parser_classes([MultiPartParser, FormParser])
def import_excel(request):
    """multipart: file, source (tên nguồn), dry_run=1|0 (mặc định 1 = chỉ xem trước), sheet (tùy chọn).

    dry_run=1: đọc ngay, trả về cột đã nhận ra, 10 dòng đầu đã chuẩn hóa, số dòng bỏ qua và cảnh báo theo số dòng,
    để người nhập kiểm tra trước khi bấm nhập thật.
    dry_run=0: lưu file vào media/imports/ rồi nhập trong TÁC VỤ NỀN (matching/data_jobs.py, như nút cào dữ liệu):
    trả về 202 + trạng thái; app hỏi tiến độ qua GET /api/mod/data-jobs/.
    """
    from matching.excel_import import ExcelImportError, import_file
    f = request.FILES.get("file")
    if not f:
        return _bad("Chưa chọn file.")
    if f.size > MAX_IMPORT_BYTES:
        return _bad("File lớn hơn 50 MB: dùng lệnh 'python manage.py import_excel' trên máy chủ.")
    dry = str(request.data.get("dry_run", "1")).lower() not in ("0", "false", "no")
    source = (request.data.get("source") or "").strip()
    if not dry:
        from matching import data_jobs
        if not source:
            return _bad("Cần đặt tên nguồn dữ liệu (VD: 'Danh sách liệt sĩ xã Hải Anh, 2026').")
        if data_jobs.status().get("state") == "running":  # kiểm tra TRƯỚC khi lưu, để không đọng file thừa
            return Response({**data_jobs.status(), "detail": "Đang có một tác vụ cập nhật dữ liệu chạy, vui lòng đợi."},
                            status=status.HTTP_409_CONFLICT)
        path = data_jobs.save_upload(f)
        started, st = data_jobs.start(request.user, "excel", {"path": str(path), "filename": f.name, "source": source,
                                                              "sheet": request.data.get("sheet") or ""})
        if not started:
            return Response({**st, "detail": "Đang có một tác vụ cập nhật dữ liệu chạy, vui lòng đợi."},
                            status=status.HTTP_409_CONFLICT)
        return Response(st, status=status.HTTP_202_ACCEPTED)
    try:
        res = import_file(f.read(), f.name, request.data.get("source", ""), dry_run=dry,
                          sheet=request.data.get("sheet") or None)
    except ExcelImportError as e:
        return _bad(str(e))
    return Response({"dry_run": dry, **res.as_dict()})


@api_view(["GET", "POST"])
@permission_classes([IsAdmin])
def data_jobs_view(request):
    """Cập nhật dữ liệu nguồn (quản trị viên).

    GET : trạng thái tác vụ gần nhất + mỗi nguồn (số bản ghi, lần cập nhật gần nhất).
    POST {"kind": "nguoiduado"|"chinhsachquandoi", "max_pages"?: int}: cào lại nguồn rồi nhập tăng dần (chạy nền).
    POST {"action": "cancel"}: dừng tác vụ đang chạy.
    Nhập file Excel: POST /api/mod/import/ (dry_run=0) – cùng cơ chế tác vụ nền.
    """
    from matching import data_jobs
    if request.method == "GET":
        return Response(data_jobs.status())
    if request.data.get("action") == "cancel":
        return Response(data_jobs.cancel(request.user))
    kind = request.data.get("kind", "")
    if kind not in data_jobs.SOURCES:
        return _bad("kind phải là nguoiduado hoặc chinhsachquandoi.")
    try:
        max_pages = int(request.data.get("max_pages") or 0) or None
    except (TypeError, ValueError):
        max_pages = None
    started, st = data_jobs.start(request.user, kind, {"max_pages": max_pages})
    if not started:
        return Response({**st, "detail": "Đang có một tác vụ cập nhật dữ liệu chạy, vui lòng đợi."},
                        status=status.HTTP_409_CONFLICT)
    return Response(st, status=status.HTTP_202_ACCEPTED)


# --- Kiểm duyệt --------------------------------------------------------------
# Cặp có ít nhất một bài của người dùng trong app: mới có người để gửi thông báo. Cặp trùng bản ghi–bản ghi
# hay bài Facebook–bài Facebook đã gộp thì không nằm trong "Đã duyệt, chưa gửi".
_HAS_USER_POST = (Q(item_a__post__isnull=False, item_a__post__external_source="")
                  | Q(item_b__post__isnull=False, item_b__post__external_source=""))
@api_view(["GET"])
@permission_classes([IsModerator])
def mod_summary(request):
    return Response({
        "pending_posts": Post.objects.filter(review_status=ReviewStatus.PENDING).count(),
        "pending_matches": MatchPair.objects.filter(status=MatchPair.Status.PENDING).count(),
        "approved_unsent": MatchPair.objects.filter(status=MatchPair.Status.APPROVED).filter(_HAS_USER_POST).count(),
        "contact_requests": MatchPair.objects.filter(status=MatchPair.Status.NOTIFIED, contact_shared_at__isnull=True)
        .filter(Q(consent_a=True) | Q(consent_b=True)).count(),
        "open_reports": Report.objects.filter(status=Report.Status.OPEN).count(),
        "contact_requests_waiting": ContactRequest.objects.filter(status=ContactRequest.Status.WAITING_MOD).count(),
        "flagged_posts": Post.objects.filter(scam_flag=True).exclude(status=Post.Status.HIDDEN).count(),
        "unverified_records": MartyrRecord.objects.filter(verification=MartyrRecord.Verification.UNVERIFIED).count(),
        "role": role_of(request.user),
    })


class ModPostSerializer(PostSerializer):
    contact_info = serializers.CharField(read_only=True)
    scam_keywords = serializers.CharField(read_only=True)
    author_email = serializers.EmailField(source="author.email", read_only=True)
    author_phone = serializers.SerializerMethodField()
    image_readings = serializers.SerializerMethodField(help_text="Chữ / liệt sĩ DeepSeek đọc được từ ảnh của bài")

    class Meta(PostSerializer.Meta):
        exclude = ["search_text", "reviewed_by"]
        extra_kwargs = {}

    def get_author_phone(self, obj):
        return getattr(getattr(obj.author, "profile", None), "phone", "")

    def get_image_readings(self, obj):
        from matching.models import ImageReading
        return [{"image_id": r.image_id, "kind": r.get_kind_display(), "useful": r.useful, "readable": r.readable,
                 "note": r.note, "persons": r.persons, "text": r.text[:1500], "imported_records": r.imported_records}
                for r in ImageReading.objects.filter(image__post=obj).order_by("image_id")]


class ModPostViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsModerator]
    serializer_class = ModPostSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = Post.objects.select_related("author__profile").prefetch_related("images", "files").annotate(
            comment_count=Count("comments", filter=Q(comments__is_hidden=False)))
        if self.action != "list":
            return qs
        st = p.get("status", ReviewStatus.PENDING)
        if st == "flagged":
            qs = qs.filter(scam_flag=True)
        elif st != "all":
            qs = qs.filter(review_status=st)
        qs = _date_range(qs, p)
        if st == ReviewStatus.REJECTED:
            return qs.order_by("-reviewed_at", "-pk")  # vừa trả về lên trước
        return qs.order_by("created_at", "pk")  # bài chờ lâu nhất lên trước

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        post = self.get_object()
        act, note = request.data.get("action"), (request.data.get("note") or "").strip()[:500]
        if act not in ("approve", "reject"):
            return _bad("action phải là approve hoặc reject.")
        if act == "reject" and not note:
            return _bad("Cần ghi lý do từ chối để người đăng sửa lại.")
        if act == "reject" and post.review_status == ReviewStatus.REJECTED:
            return _bad("Bài đã được trả về và người đăng đã nhận lý do. Đang chờ người đăng sửa.")
        post.review_status = ReviewStatus.APPROVED if act == "approve" else ReviewStatus.REJECTED
        post.reviewed_by, post.reviewed_at, post.review_note = request.user, timezone.now(), note
        post.save()
        log_action(request.user, f"post_{act}", post, note=note)
        if act == "approve":
            notify(post.author, Notification.Kind.SYSTEM, "Bài của bạn đã được duyệt",
                   f"“{post.title[:120]}” đã hiển thị công khai và được đưa vào tìm kiếm, so khớp.", post_id=post.pk)
        else:
            notify(post.author, Notification.Kind.SYSTEM, "Bài của bạn cần chỉnh sửa",
                   f"“{post.title[:100]}”. Lý do: {note}. Sửa bài xong, bài sẽ được duyệt lại.", post_id=post.pk)
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"], url_path="delete")
    def remove(self, request, pk=None):
        """Xóa hẳn bài (bài rác, bài thử, bài trả về mà người đăng bỏ không sửa). Cần lý do; người đăng được báo."""
        post = self.get_object()
        note = (request.data.get("note") or "").strip()[:500]
        if not note:
            return _bad("Cần ghi lý do xóa.")
        if post.review_status == ReviewStatus.APPROVED and not IsAdmin().has_permission(request, self):
            return _bad("Bài đã duyệt đang hiển thị công khai: chỉ quản trị viên được xóa (kiểm duyệt viên dùng Ẩn).")
        title, author = post.title, post.author
        log_action(request.user, "post_delete", post, note=note, title=title[:200])
        post.delete()
        if author.is_active:
            notify(author, Notification.Kind.SYSTEM, "Bài của bạn đã bị xóa", f"“{title[:100]}”. Lý do: {note}")
        return Response(status=status.HTTP_204_NO_CONTENT)


class ModMatchListSerializer(serializers.ModelSerializer):
    a_title = serializers.SerializerMethodField()
    b_title = serializers.SerializerMethodField()
    kind = serializers.SerializerMethodField()

    class Meta:
        model = MatchPair
        fields = ["id", "score", "status", "llm_verdict", "llm_reason", "kind", "a_title", "b_title", "updated_at",
                  "verified_at", "verify_note"]

    def _title(self, item):
        if item.post_id:
            return f"{item.post.get_kind_display()}: {item.post.title}"
        return f"Bản ghi: {item.record.full_name} ({item.record.hometown})"

    def get_a_title(self, obj):
        return self._title(obj.item_a)

    def get_b_title(self, obj):
        return self._title(obj.item_b)

    def get_kind(self, obj):
        return pair_kind(obj)


class ModMatchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsModerator]
    serializer_class = ModMatchListSerializer

    def get_queryset(self):
        qs = MatchPair.objects.select_related(
            "item_a__post__author__profile", "item_b__post__author__profile", "item_a__record", "item_b__record")
        if self.action != "list":
            return qs
        st = self.request.query_params.get("status", MatchPair.Status.PENDING)
        if st == "contact":
            qs = qs.filter(status=MatchPair.Status.NOTIFIED, contact_shared_at__isnull=True)
        elif st != "all":
            qs = qs.filter(status=st)
        if st == MatchPair.Status.APPROVED:
            qs = qs.filter(_HAS_USER_POST)  # chỉ cặp còn người để gửi thông báo
        kind = self.request.query_params.get("kind")
        if kind == "duplicate_records":
            qs = qs.filter(item_a__kind="record", item_b__kind="record")
        elif kind == "posts":
            qs = qs.exclude(item_a__kind="record", item_b__kind="record")
        return _date_range(qs, self.request.query_params, "updated_at").order_by("-score", "pk")

    def retrieve(self, request, *args, **kwargs):
        pair = self.get_object()
        a, b = side(pair.item_a, with_private=True), side(pair.item_b, with_private=True)
        data = ModMatchListSerializer(pair).data
        data.update({
            "a": a, "b": b, "rows": compare_rows(pair, a, b), "review_note": pair.review_note,
            "consent_a": pair.consent_a, "consent_b": pair.consent_b,
            "contact_shared_at": pair.contact_shared_at,
            "rules": pair_rules(pair),
        })
        return Response(data)

    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        pair = self.get_object()
        act, note = request.data.get("action"), (request.data.get("note") or "").strip()
        try:
            if act == "approve":
                approve(pair, request.user, note)
            elif act == "approve_notify":
                approve(pair, request.user, note)
                send_notification(pair, request.user)
            elif act == "notify":
                send_notification(pair, request.user)
            elif act == "verify":
                verify(pair, request.user, note)
            elif act == "reject":
                reject(pair, request.user, note)
            elif act == "contact_shared":
                mark_contact_shared(pair, request.user, provider_consent=str(
                    request.data.get("provider_consent", "")).lower() in ("1", "true", "yes"))
            else:
                return _bad("Thao tác không hợp lệ.")
        except ModerationError as e:
            return _bad(str(e))
        pair.refresh_from_db()
        return self.retrieve(request, pk=pair.pk)


class ModReportSerializer(serializers.ModelSerializer):
    reporter_name = serializers.SerializerMethodField()
    target = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = ["id", "status", "reason", "reporter_name", "target", "created_at"]

    def get_reporter_name(self, obj):
        return getattr(getattr(obj.reporter, "profile", None), "display_name", obj.reporter.username)

    def get_target(self, obj):
        if obj.comment_id:
            c = obj.comment
            return {"type": "comment", "id": c.pk, "post_id": c.post_id, "text": c.body[:300],
                    "author_id": c.author_id, "hidden": c.is_hidden}
        if obj.post_id:
            p = obj.post
            return {"type": "post", "id": p.pk, "post_id": p.pk, "text": p.title, "author_id": p.author_id,
                    "hidden": p.status == Post.Status.HIDDEN}
        return None


class ModReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsModerator]
    serializer_class = ModReportSerializer

    def get_queryset(self):
        st = self.request.query_params.get("status", Report.Status.OPEN)
        qs = Report.objects.select_related("reporter__profile", "post", "comment")
        qs = _date_range(qs if st == "all" else qs.filter(status=st), self.request.query_params)
        return qs.order_by("created_at", "pk")

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        rep = get_object_or_404(Report, pk=pk)
        act = request.data.get("action")
        if act == "hide":
            if rep.comment_id:
                Comment.objects.filter(pk=rep.comment_id).update(is_hidden=True)
            elif rep.post_id:
                post = rep.post
                post.status = Post.Status.HIDDEN
                post.save()
            rep.status = Report.Status.ACTIONED
        elif act == "dismiss":
            rep.status = Report.Status.DISMISSED
        else:
            return _bad("action phải là hide hoặc dismiss.")
        rep.save(update_fields=["status"])
        log_action(request.user, f"report_{act}", rep)
        return Response(ModReportSerializer(rep).data)


# --- Yêu cầu liên hệ (kiểm duyệt viên chuyển liên hệ) -------------------------
class ModContactRequestSerializer(serializers.ModelSerializer):
    """Phía kiểm duyệt: thấy liên hệ riêng tư của cả hai bên để chuyển cho nhau."""
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    requester = serializers.SerializerMethodField()
    target = serializers.SerializerMethodField()

    class Meta:
        model = ContactRequest
        fields = ["id", "kind", "status", "status_label", "message", "relation", "requester", "target", "created_at",
                  "owner_responded_at", "provider_consent_at", "handled_at", "mod_note", "needs_provider_consent"]

    needs_provider_consent = serializers.SerializerMethodField()

    def get_needs_provider_consent(self, obj):
        from .contact import needs_provider_consent
        return obj.kind == "contact" and needs_provider_consent(obj)

    def get_requester(self, obj):
        u = obj.requester
        prof = getattr(u, "profile", None)
        return {"id": u.pk, "name": getattr(prof, "display_name", u.username), "email": u.email,
                "phone": getattr(prof, "phone", ""), "contact": obj.requester_contact}

    def get_target(self, obj):
        if obj.post_id:
            p = obj.post
            prof = getattr(p.author, "profile", None)
            return {"type": "post", "id": p.pk, "title": p.title, "external_url": p.external_url,
                    "external": bool(p.external_source),
                    "owner": {"name": getattr(prof, "display_name", ""), "email": p.author.email,
                              "phone": getattr(prof, "phone", ""), "contact": p.contact_info}}
        r = obj.record
        return {"type": "record", "id": r.pk, "title": r.full_name, "source": r.source, "source_url": r.source_url,
                "owner": {"name": r.provider_name, "phone": r.provider_phone, "address": r.provider_address}}


class ModContactRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET ?status=waiting_mod|all; POST {id}/act/ {"action", "note", "provider_consent"?}.

    kind=contact: action forwarded|closed; người cung cấp không có tài khoản thì forwarded cần provider_consent=true.
    kind=verify : action answered|closed, note = kết quả xác minh gửi cho người hỏi."""
    permission_classes = [IsModerator]
    serializer_class = ModContactRequestSerializer

    def get_queryset(self):
        qs = ContactRequest.objects.select_related("requester__profile", "post__author__profile", "record")
        if self.action != "list":
            return qs
        st = self.request.query_params.get("status", ContactRequest.Status.WAITING_MOD)
        qs = _date_range(qs if st == "all" else qs.filter(status=st), self.request.query_params)
        return qs.order_by("created_at", "pk")

    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        from .contact import ContactError, mod_act
        req = self.get_object()
        try:
            mod_act(req, request.user, request.data.get("action", ""), request.data.get("note", ""),
                    provider_consent=str(request.data.get("provider_consent", "")).lower() in ("1", "true", "yes"))
        except ContactError as e:
            return _bad(str(e))
        return Response(self.get_serializer(req).data)


# --- Quản trị viên -----------------------------------------------------------
class AdminUserSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    system_role = serializers.SerializerMethodField()
    post_count = serializers.IntegerField(read_only=True)
    report_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "display_name", "role", "system_role", "is_active", "date_joined",
                  "post_count", "report_count"]

    def get_display_name(self, u):
        return getattr(getattr(u, "profile", None), "display_name", u.username)

    def get_role(self, u):
        return getattr(getattr(u, "profile", None), "role", "")

    def get_system_role(self, u):
        return role_of(u)


class AdminUserViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdmin]
    serializer_class = AdminUserSerializer

    def get_queryset(self):
        qs = User.objects.select_related("profile").annotate(
            post_count=Count("posts", distinct=True),
            report_count=Count("posts__reports", distinct=True) + Count("comments__reports", distinct=True),
        )
        q = (self.request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(profile__display_name__icontains=q))
        f = self.request.query_params.get("filter")
        if f == "moderators":
            qs = qs.filter(Q(is_superuser=True) | Q(groups__name__in=["Kiểm duyệt viên", "Quản trị viên"])).distinct()
        elif f == "locked":
            qs = qs.filter(is_active=False)
        elif f == "reported":
            qs = qs.filter(report_count__gt=0)
        return qs.order_by("-report_count", "-date_joined")

    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        target = get_object_or_404(User, pk=pk)
        act = request.data.get("action")
        if target == request.user:
            return _bad("Không thể tự thay đổi quyền của chính mình.")
        if target.is_superuser and not request.user.is_superuser:
            return _bad("Không thể thay đổi tài khoản quản trị cấp cao.")
        if act == "make_moderator":
            set_moderator(target, True)
            notify(target, Notification.Kind.SYSTEM, "Bạn đã được cấp quyền kiểm duyệt",
                   "Mở mục Kiểm duyệt trong ứng dụng để bắt đầu.")
        elif act == "remove_moderator":
            set_moderator(target, False)
        elif act == "lock":
            target.is_active = False
            target.save(update_fields=["is_active"])
            Token.objects.filter(user=target).delete()  # đăng xuất ngay trên mọi thiết bị
        elif act == "unlock":
            target.is_active = True
            target.save(update_fields=["is_active"])
        else:
            return _bad("Thao tác không hợp lệ.")
        log_action(request.user, f"user_{act}", target, reason=(request.data.get("reason") or "")[:300])
        target = self.get_queryset().get(pk=target.pk)
        return Response(self.get_serializer(target).data)

