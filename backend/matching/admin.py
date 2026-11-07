from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html

from .models import AuditLog, Case, CaseMember, Extraction, MartyrRecord, MatchItem, MatchPair
from .places import province_name
from .scoring import WEIGHTS
from .services import ModerationError, approve, mark_contact_shared, reject, send_notification


@admin.register(MartyrRecord)
class MartyrRecordAdmin(admin.ModelAdmin):
    list_display = ["full_name", "birth_year", "hometown", "unit", "death_year", "cemetery", "source"]
    search_fields = ["full_name", "aliases", "hometown", "cemetery"]
    list_filter = ["source"]


FIELD_LABELS = {
    "name": "Họ tên", "birth_year": "Năm sinh", "death_year": "Năm hy sinh", "province": "Tỉnh",
    "district": "Huyện", "commune": "Xã", "unit": "Đơn vị", "parents": "Cha mẹ", "cemetery": "Nghĩa trang",
}


def _side(item: MatchItem) -> dict:
    """Dữ liệu hiển thị một bên của cặp khớp trên màn hình duyệt."""
    if item.post_id:
        p = item.post
        raw = {
            "name": f"{p.martyr_name} {('(' + p.aliases + ')') if p.aliases else ''}".strip(),
            "birth_year": p.birth_year, "death_year": p.death_year,
            "province": p.hometown_province, "district": p.hometown_district, "commune": p.hometown_commune,
            "unit": p.unit, "parents": " / ".join(x for x in (p.father_name, p.mother_name) if x),
            "cemetery": p.cemetery or p.known_burial,
        }
        header = {
            "label": f"{p.get_kind_display()} – bài #{p.pk}", "title": p.title, "body": p.body,
            "url": reverse("admin:community_post_change", args=[p.pk]), "scam": p.scam_flag,
            "author": getattr(getattr(p.author, "profile", None), "display_name", p.author.username),
            "extra": {"Vị trí mộ": p.grave_location, "Bia ghi": p.inscription, "Nơi hy sinh": p.death_place},
            "images": [i.image.url for i in p.images.all()],
        }
    else:
        r = item.record
        raw = {
            "name": f"{r.full_name} {('(' + r.aliases + ')') if r.aliases else ''}".strip(),
            "birth_year": r.birth_year, "death_year": r.death_year, "province": r.hometown,
            "district": "", "commune": "", "unit": r.unit, "parents": "", "cemetery": r.cemetery,
        }
        header = {
            "label": f"Bản ghi nguồn – {r.source}", "title": r.full_name, "body": "",
            "url": reverse("admin:matching_martyrrecord_change", args=[r.pk]), "scam": False, "author": r.source,
            "extra": {"Vị trí mộ": r.grave_location, "Mã nguồn": r.source_ref}, "images": [],
        }
    # Trường không có trong form: hiện giá trị hệ thống đã trích từ văn bản
    derived = {"birth_year": item.birth_year, "death_year": item.death_year}
    for key, val in derived.items():
        if not raw.get(key) and val:
            raw[key] = f"{val} (trích từ văn bản)"
    norm = {
        "name": ", ".join(item.all_names), "province": ", ".join(province_name(p) for p in sorted(item.province_set)),
        "unit": ", ".join(item.units).upper(), "district": item.district, "commune": item.commune,
        "cemetery": item.cemetery, "parents": ", ".join(item.parents),
    }
    return {"raw": raw, "norm": norm, **header}


@admin.register(MatchPair)
class MatchPairAdmin(admin.ModelAdmin):
    list_display = ["id", "score_badge", "status", "llm_verdict", "side_a", "side_b", "reviewed_by", "updated_at"]
    list_filter = ["status", "llm_verdict"]
    search_fields = ["item_a__norm_name", "item_b__norm_name"]
    list_select_related = ["item_a__post", "item_b__post", "item_a__record", "item_b__record", "reviewed_by"]

    def get_queryset(self, request):
        return super().get_queryset(request).order_by("-score")

    def changelist_view(self, request, extra_context=None):
        # Mặc định mở hàng chờ duyệt
        if not request.GET and request.path == reverse("admin:matching_matchpair_changelist"):
            return redirect(request.path + "?status__exact=pending")
        return super().changelist_view(request, extra_context)

    @admin.display(description="Điểm", ordering="score")
    def score_badge(self, obj):
        color = "#1a7f37" if obj.score >= 80 else "#9a6700" if obj.score >= 60 else "#6e7781"
        return format_html('<b style="color:{}">{}</b>', color, f"{obj.score:.0f}")

    @admin.display(description="Bên A")
    def side_a(self, obj):
        return str(obj.item_a)

    @admin.display(description="Bên B")
    def side_b(self, obj):
        return str(obj.item_b)

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        return [
            path("<int:pk>/review/", self.admin_site.admin_view(self.review_view), name="matching_matchpair_review"),
        ] + super().get_urls()

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return redirect("admin:matching_matchpair_review", pk=object_id)

    def review_view(self, request, pk):
        pair = get_object_or_404(MatchPair.objects.select_related(
            "item_a__post__author__profile", "item_b__post__author__profile", "item_a__record", "item_b__record"), pk=pk)
        if request.method == "POST":
            if not self.has_change_permission(request, pair):
                messages.error(request, "Bạn không có quyền duyệt.")
                return redirect(request.path)
            act, note = request.POST.get("action"), request.POST.get("note", "").strip()
            try:
                if act == "approve":
                    approve(pair, request.user, note)
                    messages.success(request, "Đã duyệt và gom vào hồ sơ liệt sĩ.")
                elif act == "approve_notify":
                    approve(pair, request.user, note)
                    n = send_notification(pair, request.user)
                    messages.success(request, f"Đã duyệt và gửi thông báo cho {n} người.")
                elif act == "notify":
                    n = send_notification(pair, request.user)
                    messages.success(request, f"Đã gửi thông báo cho {n} người.")
                elif act == "reject":
                    reject(pair, request.user, note)
                    messages.success(request, "Đã từ chối. Cặp này sẽ không được đề xuất lại.")
                elif act == "contact_shared":
                    mark_contact_shared(pair, request.user)
                    messages.success(request, "Đã ghi nhận chuyển liên hệ.")
            except ModerationError as e:
                messages.error(request, str(e))
                return redirect(request.path)
            nxt = MatchPair.objects.filter(status=MatchPair.Status.PENDING).order_by("-score").first()
            if act != "contact_shared" and nxt:
                return redirect("admin:matching_matchpair_review", pk=nxt.pk)
            return redirect(request.path)

        a, b = _side(pair.item_a), _side(pair.item_b)
        fields = pair.score_breakdown.get("fields", {})
        rows = []
        for key, label in FIELD_LABELS.items():
            sim = fields.get(key)
            css = "na" if sim is None else "hi" if sim >= 0.85 else "mid" if sim >= 0.5 else "lo"
            rows.append({"label": label, "weight": WEIGHTS[key], "sim": sim, "css": css,
                         "a": a["raw"].get(key), "b": b["raw"].get(key),
                         "a_norm": a["norm"].get(key, ""), "b_norm": b["norm"].get(key, "")})
        contacts = None
        if pair.status == MatchPair.Status.NOTIFIED:
            contacts = []
            for it, consent in ((pair.item_a, pair.consent_a), (pair.item_b, pair.consent_b)):
                if it.post_id:
                    u = it.post.author
                    prof = getattr(u, "profile", None)
                    contacts.append({"name": getattr(prof, "display_name", u.username), "email": u.email,
                                     "phone": getattr(prof, "phone", ""), "consent": consent})
        ctx = {
            **self.admin_site.each_context(request), "title": f"Duyệt cặp khớp #{pair.pk}", "pair": pair,
            "a": a, "b": b, "rows": rows, "opts": self.model._meta, "contacts": contacts,
            "history": AuditLog.objects.filter(target_type="matchpair", target_id=pair.pk).select_related("actor"),
            "pending_count": MatchPair.objects.filter(status=MatchPair.Status.PENDING).count(),
        }
        return render(request, "admin/matching/review.html", ctx)


class CaseMemberInline(admin.TabularInline):
    model = CaseMember
    extra = 0
    readonly_fields = ["item", "confidence", "confirmed_by", "via_pair", "created_at"]
    can_delete = False


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "member_count", "updated_at"]
    search_fields = ["title"]
    readonly_fields = ["summary"]
    inlines = [CaseMemberInline]

    @admin.display(description="Số nguồn")
    def member_count(self, obj):
        return obj.members.count()


@admin.register(MatchItem)
class MatchItemAdmin(admin.ModelAdmin):
    list_display = ["id", "kind", "norm_name", "birth_year", "province_keys", "case", "dirty", "active"]
    list_filter = ["kind", "dirty", "active"]
    search_fields = ["norm_name"]
    readonly_fields = [f.name for f in MatchItem._meta.fields]


@admin.register(Extraction)
class ExtractionAdmin(admin.ModelAdmin):
    list_display = ["source_type", "source_id", "extractor_version", "used_llm", "relevant", "updated_at"]
    list_filter = ["source_type", "used_llm", "relevant"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "target_type", "target_id"]
    list_filter = ["action"]
    readonly_fields = ["created_at", "actor", "action", "target_type", "target_id", "detail"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
