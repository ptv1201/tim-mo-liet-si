"""Các thao tác của người kiểm duyệt. Mọi thao tác đều ghi AuditLog."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from community.models import Notification
from community.notify import notify

from .models import AuditLog, Case, CaseMember, MatchItem, MatchPair
from .scoring import Profile

User = get_user_model()


class ModerationError(Exception):
    pass


def log_action(actor, action: str, obj, **detail):
    AuditLog.objects.create(actor=actor, action=action, target_type=obj._meta.model_name, target_id=obj.pk, detail=detail)


def _case_summary(case: Case) -> dict:
    prof = Profile()
    for it in case.items.all():
        prof = prof.merged(Profile.from_item(it))
    return {
        "names": prof.names, "birth_year": prof.birth_year, "death_year": prof.death_year,
        "provinces": sorted(prof.provinces), "units": sorted(prof.units), "cemetery": prof.cemetery,
    }


def _attach(case: Case, item: MatchItem, pair: MatchPair, user, dirty: bool = True):
    item.case = case
    fields = ["case"]
    if dirty:
        item.dirty = True  # tìm lại ứng viên với hồ sơ gộp của case
        fields.append("dirty")
    item.save(update_fields=fields)
    CaseMember.objects.update_or_create(
        item=item, defaults={"case": case, "confidence": pair.score, "confirmed_by": user, "via_pair": pair}
    )


# Trường dùng để chọn bản ghi đại diện: bản ghi ghi được nhiều thông tin nhất
_FILL_FIELDS = ("birth_year", "death_year", "hometown", "unit", "death_place", "cemetery", "grave_location",
                "father_name", "mother_name")


def refresh_primary(case: Case | None) -> None:
    """Chọn bản ghi ĐẠI DIỆN của hồ sơ (luật D15): đã xác minh > nguồn nhà nước > ghi đủ nhiều trường > nạp trước.
    Các bản ghi khác trong hồ sơ trỏ `merged_into` về bản ghi đó; tìm kiếm chỉ hiện bản ghi đại diện.
    Dùng update() để không đổi updated_at (tránh dựng lại khóa so khớp của cả nguồn)."""
    from .models import MartyrRecord
    if case is None:
        return
    recs = list(MartyrRecord.objects.filter(match_item__case=case))
    if not recs:
        return
    V, K = MartyrRecord.Verification, MartyrRecord.SourceKind
    rank = lambda r: (r.verification != V.VERIFIED, r.source_kind != K.OFFICIAL,  # noqa: E731
                      -sum(1 for f in _FILL_FIELDS if getattr(r, f)), r.pk)
    recs.sort(key=rank)
    primary = recs[0]
    others = [r.pk for r in recs[1:] if r.merged_into_id != primary.pk]
    if others:
        MartyrRecord.objects.filter(pk__in=others).update(merged_into=primary)
    if primary.merged_into_id:
        MartyrRecord.objects.filter(pk=primary.pk).update(merged_into=None)
    # Bản ghi cũ từng làm đại diện: bỏ phần tổng hợp, dựng lại văn bản tìm kiếm của riêng nó
    for r in recs[1:]:
        if r.combined:
            r.combined = None
            MartyrRecord.objects.filter(pk=r.pk).update(combined=None, search_text=r.build_search_text())
    combined = combine_fields(primary, recs[1:])
    if combined != (primary.combined or None):
        primary.combined = combined
        MartyrRecord.objects.filter(pk=primary.pk).update(combined=combined, search_text=primary.build_search_text())


# Trường được TỔNG HỢP từ các nguồn cùng hồ sơ vào bản ghi đại diện (khi bản ghi đại diện để trống)
COMBINE_FIELDS = ("birth_year", "death_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
                  "death_reason", "death_place", "cemetery", "grave_location", "father_name", "mother_name",
                  "relatives", "relics", "burial_story")


def combine_fields(primary, others) -> dict | None:
    """Trường bản ghi đại diện để trống → lấy từ nguồn khác, theo thứ tự ưu tiên của nguồn (đã xác minh, nhà nước,
    ghi nhiều trường). Không ghi đè giá trị bản ghi đại diện đã có; giá trị lệch nhau vẫn xem được ở từng nguồn."""
    out = {}
    for f in COMBINE_FIELDS:
        if getattr(primary, f):
            continue
        for r in others:
            v = getattr(r, f)
            if v:
                out[f] = {"value": v, "source": r.source, "record": r.pk}
                break
    return out or None


@transaction.atomic
def merge_into_case(pair: MatchPair, user, rescan_only: set | None = None) -> Case:
    """Gộp hai mục của cặp vào một hồ sơ. rescan_only=None: mọi thành viên của hồ sơ quét lại với hồ sơ gộp.
    rescan_only={pk,…}: chỉ các mục đó quét lại — dùng khi NẠP nguồn lớn (luật D15): mục mới nạp tự quét bằng hồ sơ
    gộp, nên không bắt bản ghi cũ (VD 600.000 mộ) quét lại theo từng lần gộp."""
    from .models import MartyrRecord
    a, b = pair.item_a, pair.item_b
    rescan = (lambda it: True) if rescan_only is None else (lambda it: it.pk in rescan_only)
    if a.case_id and b.case_id and a.case_id != b.case_id:
        keep, drop = sorted([a.case, b.case], key=lambda c: -c.items.count())
        for it in list(drop.items.all()):
            it.case = keep
            fields = ["case"]
            if rescan(it):
                it.dirty = True
                fields.append("dirty")
            it.save(update_fields=fields)
        CaseMember.objects.filter(case=drop).update(case=keep)
        MartyrRecord.objects.filter(match_item__case=keep).update(merged_into=None)  # chọn lại đại diện bên dưới
        log_action(user, "case_merge", keep, merged_case=drop.pk)
        drop.delete()
        case = keep
    else:
        case = a.case or b.case or Case.objects.create(title=(a.norm_name or b.norm_name or "chưa rõ tên").title())
    for it in (a, b):
        if it.case_id != case.pk or not hasattr(it, "membership"):
            _attach(case, it, pair, user, dirty=rescan(it))
    # Các thành viên khác của case cũng cần quét lại vì hồ sơ gộp đã đổi
    if rescan_only is None:
        case.items.update(dirty=True)
    case.summary = _case_summary(case)
    case.save()
    refresh_primary(case)
    return case


def is_duplicate_records(pair: MatchPair) -> bool:
    return bool(pair.item_a.record_id and pair.item_b.record_id)


def approve(pair: MatchPair, user, note: str = "", merge: bool | None = None,
            rescan_only: set | None = None) -> MatchPair:
    """Duyệt cặp. Cặp có bài đăng (gia đình tìm mộ ↔ thông tin mộ): chỉ là GỢI Ý đáng báo cho các bên, CHƯA gộp hồ
    sơ — phải "Xác minh" riêng (luật D14). Hai bản ghi nguồn trùng nhau: duyệt = xác nhận trùng dữ liệu, gộp luôn.
    merge=True: gộp ngay (dùng cho tự gộp trùng chắc chắn, luật M27)."""
    if pair.status not in (MatchPair.Status.PENDING, MatchPair.Status.AUTO_LOW, MatchPair.Status.REJECTED):
        raise ModerationError("Cặp này đã được duyệt hoặc đã gửi thông báo.")
    if merge is None:
        merge = is_duplicate_records(pair)
    with transaction.atomic():
        pair.status = MatchPair.Status.APPROVED
        pair.reviewed_by, pair.reviewed_at = user, timezone.now()
        if note:
            pair.review_note = note
        case = None
        if merge:
            pair.verified_at, pair.verified_by = timezone.now(), user
            pair.verify_note = note or "Xác nhận trùng dữ liệu giữa hai nguồn"
        pair.save()
        if merge:
            case = merge_into_case(pair, user, rescan_only=rescan_only)
        log_action(user, "pair_approve", pair, case=case.pk if case else None, score=pair.score, note=note)
    return pair


def verify(pair: MatchPair, user, evidence: str) -> MatchPair:
    """Xác nhận ĐÚNG là một liệt sĩ, có căn cứ (đối chiếu nguồn nhà nước, gia đình xác nhận…): gộp vào một hồ sơ."""
    evidence = (evidence or "").strip()
    if not evidence:
        raise ModerationError("Cần ghi căn cứ xác minh (VD: đối chiếu Cổng thông tin liệt sĩ, Sở LĐ-TB&XH, "
                              "gia đình xác nhận qua giấy báo tử…).")
    if pair.verified_at:
        raise ModerationError("Cặp này đã được xác minh.")
    with transaction.atomic():
        if pair.status in (MatchPair.Status.PENDING, MatchPair.Status.AUTO_LOW, MatchPair.Status.REJECTED):
            pair.status = MatchPair.Status.APPROVED
            pair.reviewed_by, pair.reviewed_at = user, timezone.now()
        pair.verified_at, pair.verified_by, pair.verify_note = timezone.now(), user, evidence
        pair.save()
        case = merge_into_case(pair, user)
        log_action(user, "pair_verify", pair, case=case.pk, evidence=evidence)
    return pair


AUTO_MERGE_MIN = 99.95  # điểm làm tròn 100
COMMUNITY_MERGE_MIN = 98.5  # luật D16 (nhập vào M27): hai bản ghi nguồn cộng đồng từ 99 điểm (làm tròn)


def merge_note(pair: MatchPair, reason: str) -> str:
    pts = "100 điểm" if pair.score >= AUTO_MERGE_MIN else "từ 99 điểm"
    return f"{AUTO_MERGE_NOTE} ({pts}, {reason})"


def merge_conflicts(pair: MatchPair) -> list[str]:
    """Luật D17: các trường mâu thuẫn nếu gộp hai bản ghi của cặp — giữa hai bản ghi, và giữa mỗi bản ghi với các bản
    ghi đã có trong hồ sơ bên kia (tránh gộp bắc cầu A~B, B~C mà A, C ghi khác nhau). Rỗng = được tự gộp."""
    from .conflicts import case_conflicts, conflicting_fields
    a, b = pair.item_a, pair.item_b
    if not (a.record_id and b.record_id):
        return []
    out = conflicting_fields(a.record, b.record)
    if a.case_id != b.case_id or not a.case_id:
        for rec, other in ((a.record, b), (b.record, a)):
            if other.case_id:
                out += [f for f in case_conflicts(rec, other.case) if f not in out]
    return out


def auto_merge_reason(pair: MatchPair) -> str:
    """Lý do được TỰ GỘP một cặp 100 điểm, hoặc "" nếu phải để người duyệt (luật M27).

    - hai bản ghi CÙNG NGUỒN (VD cùng một bia mộ đọc từ hai ảnh, một dòng bị nhập hai lần);
    - hai bản ghi KHÁC NGUỒN nhưng cùng họ tên, quê, năm hy sinh (nhiều danh sách mộ cùng chép một liệt sĩ);
    - hai bài đều nhập từ nhóm Facebook (một bài được đăng lại nhiều lần trong nhóm);
    - hai bài của CÙNG một người đăng có nội dung y hệt (đăng lại).
    Không tự gộp: mộ không rõ tên ("02 đ/c không nhớ tên"), tên chỉ một chữ, bản ghi khác nguồn thiếu năm hy sinh,
    bài ↔ bản ghi (kết quả tìm mộ, cần người xem để báo cho người đăng).
    """
    from .normalize import is_nameless, norm
    a, b = pair.item_a, pair.item_b
    if pair.score < AUTO_MERGE_MIN:
        # Luật D16 nhập vào M27: hai BẢN GHI đều thuộc nguồn cộng đồng thì từ 99 điểm đã được tự gộp
        from .models import MartyrRecord
        K = MartyrRecord.SourceKind.COMMUNITY
        if not (pair.score >= COMMUNITY_MERGE_MIN and a.record_id and b.record_id
                and a.record.source_kind == K and b.record.source_kind == K):
            return ""
    # Tên khác dấu (Trí/Tri, Tám/Tâm) không bao giờ tự gộp (luật M28), kể cả cặp chấm từ phiên bản cũ
    from .scoring import _accent_sim
    if a.accent_name and b.accent_name and _accent_sim([a.accent_name], [b.accent_name]) is not None:
        return ""
    if a.record_id and b.record_id:
        ra, rb = a.record, b.record
        if is_nameless(ra.full_name) or is_nameless(rb.full_name):
            return ""
        if min(len(a.norm_name.split()), len(b.norm_name.split())) < 2:
            return ""
        # Luật D17: có trường cả hai cùng ghi mà ghi khác nhau (kể cả với bản ghi đã có trong hồ sơ) -> không tự gộp
        if merge_conflicts(pair):
            return ""
        if pair.score < AUTO_MERGE_MIN:
            return "hai danh sách cộng đồng, không trường nào ghi khác (D16)"
        if ra.source == rb.source:
            return "hai bản ghi cùng nguồn"
        # Hai danh sách mộ khác nguồn (file 600.000 mộ, file đính kèm bài, danh sách đọc từ ảnh…) cùng ghi một
        # người: điểm 100 ở cặp bản ghi đã đòi họ tên gần như y hệt + cùng quê (pipeline.process_dirty); thêm điều
        # kiện cả hai cùng ghi năm hy sinh và trùng nhau để chắc chắn.
        if ra.death_year and ra.death_year == rb.death_year:
            if pair.score_breakdown.get("same_place_by") == "cemetery":
                return "hai danh sách mộ cùng nghĩa trang ghi cùng họ tên, năm sinh, năm hy sinh"
            return "hai danh sách mộ khác nguồn ghi cùng một người"
        return ""
    if a.post_id and b.post_id:
        pa, pb = a.post, b.post
        if pa.external_source and pb.external_source:
            return "hai bài cùng nhóm Facebook (đăng lại)"
        body_a, body_b = norm(pa.body or ""), norm(pb.body or "")
        if pa.author_id == pb.author_id and len(body_a) >= 20 and body_a == body_b:
            return "cùng người đăng lại nội dung y hệt"
    return ""


D17_CLOSE_NOTE = "Tự đóng: không gộp theo luật D17"


def auto_close_conflict(pair: MatchPair) -> list[str]:
    """Luật D17 (chủ dự án, 17/12/2026): cặp hai BẢN GHI nguồn cộng đồng đủ điểm tự gộp (từ 99) nhưng hai nguồn xung
    đột nội dung thì KHÔNG GỘP: đóng cặp (từ chối) thay vì để hàng chờ. Trả về các trường xung đột nếu đã đóng.
    Người duyệt vẫn mở lại và duyệt được (approve nhận cặp đã từ chối)."""
    from .models import MartyrRecord
    a, b = pair.item_a, pair.item_b
    K = MartyrRecord.SourceKind.COMMUNITY
    if (pair.status != MatchPair.Status.PENDING or pair.score < COMMUNITY_MERGE_MIN or not (a.record_id and b.record_id)
            or a.record.source_kind != K or b.record.source_kind != K):
        return []
    fields = merge_conflicts(pair)
    if fields:
        reject(pair, None, f"{D17_CLOSE_NOTE} (hai nguồn ghi khác nhau ở {', '.join(fields)})")
    return fields


def auto_merge_duplicates(user=None) -> dict:
    """Tự gộp mọi cặp đang chờ đủ điều kiện auto_merge_reason. Trả về số cặp đã gộp theo lý do."""
    from django.conf import settings
    qs = (MatchPair.objects.filter(status=MatchPair.Status.PENDING, score__gte=COMMUNITY_MERGE_MIN,
                                   scorer_version=settings.MATCHING["SCORER_VERSION"])
          .select_related("item_a__post", "item_b__post", "item_a__record", "item_b__record"))
    done: dict = {}
    for p in qs:
        reason = auto_merge_reason(p)
        if not reason:
            if auto_close_conflict(p):
                done["đóng, không gộp (D17)"] = done.get("đóng, không gộp (D17)", 0) + 1
            continue
        try:
            approve(p, user, merge_note(p, reason), merge=True)
        except ModerationError:
            continue
        done[reason] = done.get(reason, 0) + 1
    return done


AUTO_MERGE_NOTE = "Tự gộp"
AUTO_NOTES = (AUTO_MERGE_NOTE, "Duyệt tự động")  # cặp do MÁY gộp (M27, D15, D16): tách lại được khi luật đổi


def _uncombine(record_pks):
    """Bản ghi không còn là đại diện của hồ sơ nào: bỏ phần thông tin tổng hợp từ nguồn khác."""
    from .models import MartyrRecord
    for r in MartyrRecord.objects.filter(pk__in=record_pks, combined__isnull=False):
        r.combined = None
        MartyrRecord.objects.filter(pk=r.pk).update(combined=None, search_text=r.build_search_text())


@transaction.atomic
def split_conflicting_members(case: Case) -> list:
    """Luật D17 cho hồ sơ đã có: giữ các bản ghi theo thứ tự vào hồ sơ; bản ghi do MÁY gộp mà ghi khác (ở trường cả
    hai cùng có) với một bản ghi đã giữ thì bị tách khỏi hồ sơ. Bản ghi do người duyệt / xác minh đưa vào luôn được giữ.
    Trả về danh sách mục đã tách. Hồ sơ còn dưới 2 mục thì bỏ hồ sơ."""
    from .conflicts import conflicting_fields
    from .models import MartyrRecord
    members = list(CaseMember.objects.filter(case=case, item__kind=MatchItem.Kind.RECORD)
                   .select_related("item__record", "via_pair").order_by("pk"))
    if len(members) < 2:
        return []

    def by_machine(m):
        p = m.via_pair
        return p is None or (p.review_note or "").startswith(AUTO_NOTES) and not (p.reviewed_by_id or p.verified_by_id)
    # người duyệt đưa vào trước, rồi tới máy, mỗi nhóm theo thứ tự vào hồ sơ
    members.sort(key=lambda m: (by_machine(m), m.pk))
    kept, split = [], []
    for m in members:
        rec = m.item.record
        bad = [f for k in kept for f in conflicting_fields(rec, k.item.record)]
        if bad and by_machine(m):
            split.append((m, bad))
        else:
            kept.append(m)
    if not split:
        return []
    for m, bad in split:
        it = m.item
        m.delete()
        MatchItem.objects.filter(pk=it.pk).update(case=None, dirty=True)
        MartyrRecord.objects.filter(pk=it.record_id).update(merged_into=None)
        _uncombine([it.record_id])
        # cặp máy đã duyệt nối bản ghi này với bản ghi còn trong hồ sơ: về hàng chờ cho người xem
        kept_items = [k.item_id for k in kept]
        for p in MatchPair.objects.filter(Q(item_a=it, item_b_id__in=kept_items) | Q(item_b=it, item_a_id__in=kept_items),
                                          status=MatchPair.Status.APPROVED):
            if (p.review_note or "").startswith(AUTO_NOTES):
                p.status = MatchPair.Status.PENDING
                p.reviewed_by = p.reviewed_at = p.verified_at = p.verified_by = None
                p.verify_note = ""
                p.review_note = (p.review_note + f"\n[Tách lại: luật D17, hai nguồn ghi khác nhau ở "
                                 f"{', '.join(dict.fromkeys(bad))}]").strip()
                p.save()
        log_action(None, "case_split_d17", case, item=it.pk, fields=list(dict.fromkeys(bad)))
    MartyrRecord.objects.filter(match_item__case=case).update(merged_into=None)
    rest = list(case.items.all())
    if len(rest) < 2:
        _uncombine([r.record_id for r in rest if r.record_id])
        CaseMember.objects.filter(case=case).delete()
        case.items.update(case=None, dirty=True)
        case.delete()
    else:
        case.summary = _case_summary(case)
        case.save()
        refresh_primary(case)
    return [m.item for m, _ in split]


def detach_pair(pair: MatchPair) -> bool:
    """Gỡ mục mà cặp này đã gắn vào hồ sơ (ngược với merge_into_case). Hồ sơ còn dưới 2 mục thì bỏ hồ sơ."""
    from .models import MartyrRecord
    detached = 0
    for it in (pair.item_a, pair.item_b):
        m = getattr(it, "membership", None)
        if m is not None and m.via_pair_id == pair.pk:
            case = m.case
            m.delete()
            MatchItem.objects.filter(pk=it.pk).update(case=None, dirty=True)
            detached += 1
            # Bản ghi tách ra lại hiện riêng trong tìm kiếm; bản ghi đại diện của hồ sơ được chọn lại
            MartyrRecord.objects.filter(match_item__case=case).update(merged_into=None)
            if it.record_id:
                MartyrRecord.objects.filter(pk=it.record_id).update(merged_into=None)
                _uncombine([it.record_id])
            rest = list(case.items.all())
            if len(rest) < 2:  # hồ sơ chỉ còn một mục: bỏ hồ sơ
                _uncombine([r.record_id for r in rest if r.record_id])
                CaseMember.objects.filter(case=case).delete()
                case.items.update(case=None, dirty=True)
                case.delete()
            else:
                case.items.update(dirty=True)
                case.summary = _case_summary(case)
                case.save()
                refresh_primary(case)
            break  # một cặp chỉ gắn thêm MỘT mục vào hồ sơ; tách mục đó là đủ
    return bool(detached)


@transaction.atomic
def undo_auto_merge(pair: MatchPair, reason: str, user=None) -> bool:
    """Tách lại một cặp do MÁY tự gộp (luật M27) khi chấm lại thấy không còn đủ điều kiện (VD tên khác dấu, M28).
    Cặp do người duyệt bấm, hoặc đã gửi thông báo, thì KHÔNG động tới. Cặp quay về hàng chờ cho người xem."""
    if pair.status != MatchPair.Status.APPROVED or not (pair.review_note or "").startswith(AUTO_NOTES):
        return False
    if not detach_pair(pair):
        return False
    pair.verified_at, pair.verified_by, pair.verify_note = None, None, ""
    pair.status = MatchPair.Status.PENDING
    pair.reviewed_by, pair.reviewed_at = None, None
    pair.review_note = (pair.review_note + f"\n[Tách lại: {reason}]").strip()
    pair.save()
    log_action(user, "pair_unmerge", pair, reason=reason)
    return True


def reject(pair: MatchPair, user, note: str = "") -> MatchPair:
    """Từ chối cặp. Với cặp ĐÃ duyệt / đã gửi thông báo / đã gộp hồ sơ (sau khi liên hệ, đối chiếu thấy KHÔNG khớp):
    bắt buộc ghi lý do, tách khỏi hồ sơ nếu đã gộp, và báo lại cho người đăng đã nhận thông báo (luật D14)."""
    was = pair.status
    if was == MatchPair.Status.REJECTED:
        raise ModerationError("Cặp này đã bị từ chối.")
    if was in (MatchPair.Status.APPROVED, MatchPair.Status.NOTIFIED):
        if not (note or "").strip():
            raise ModerationError("Cần ghi lý do không khớp (VD: gia đình đối chiếu giấy báo tử thấy khác đơn vị).")
        with transaction.atomic():
            merged = detach_pair(pair)
            pair.verified_at, pair.verified_by, pair.verify_note = None, None, ""
            pair.status = MatchPair.Status.REJECTED
            pair.reviewed_by, pair.reviewed_at = user, timezone.now()
            pair.review_note = (pair.review_note + f"\n[Không khớp sau khi {'báo' if was == MatchPair.Status.NOTIFIED else 'duyệt'}: {note}]").strip()
            pair.save()
            sent = 0
            if was == MatchPair.Status.NOTIFIED:
                for author in _authors(pair):
                    if author is None:
                        continue
                    sent += notify(
                        author, Notification.Kind.MATCH,
                        "Cập nhật: thông tin gợi ý trước đây KHÔNG khớp",
                        "Sau khi đối chiếu, người kiểm duyệt xác định thông tin đã báo cho bạn trước đây không phải "
                        f"cùng một liệt sĩ. Lý do: {note}. Xin lỗi vì sự bất tiện; hệ thống sẽ tiếp tục tìm kiếm.",
                        match_id=pair.pk,
                    ) is not None
            log_action(user, "pair_mismatch", pair, note=note, was=was, unmerged=merged, recipients=sent)
        return pair
    pair.status = MatchPair.Status.REJECTED
    pair.reviewed_by, pair.reviewed_at = user, timezone.now()
    if note:
        pair.review_note = note
    pair.save()
    log_action(user, "pair_reject", pair, score=pair.score, note=note)
    return pair


def _authors(pair: MatchPair):
    return [it.post.author if it.post_id else None for it in (pair.item_a, pair.item_b)]


def send_notification(pair: MatchPair, user) -> int:
    """Gửi thông báo cho tác giả hai bài. Không bao giờ gửi lần hai."""
    if pair.status == MatchPair.Status.NOTIFIED:
        raise ModerationError("Cặp này đã gửi thông báo rồi.")
    if pair.status != MatchPair.Status.APPROVED:
        raise ModerationError("Phải duyệt cặp trước khi gửi thông báo.")
    sent = 0
    for author, other in zip(_authors(pair), (pair.item_b, pair.item_a)):
        if author is None:
            continue
        other_desc = (
            f"bài “{other.post.title}”" if other.post_id else f"dữ liệu {other.record.source}"
        )
        n = notify(
            author, Notification.Kind.MATCH,
            "Có thông tin có thể liên quan đến liệt sĩ bạn quan tâm",
            f"Người kiểm duyệt thấy {other_desc} có thể nói về cùng một liệt sĩ. "
            "Đây là GỢI Ý, CHƯA XÁC MINH. Hãy kiểm tra kỹ và không chuyển tiền cho bất kỳ ai.",
            match_id=pair.pk,
        )
        sent += n is not None
    pair.status = MatchPair.Status.NOTIFIED
    pair.notified_at = timezone.now()
    pair.save(update_fields=["status", "notified_at", "updated_at"])
    log_action(user, "pair_notify", pair, recipients=sent)
    return sent


def _record_sides(pair: MatchPair):
    return [it.record for it in (pair.item_a, pair.item_b) if it.record_id]


def _has_collected_side(pair: MatchPair) -> bool:
    """Một bên là dữ liệu sưu tầm (bản ghi admin nhập / bài nhập từ Facebook): không có ai trong app để kết nối,
    người dùng tự liên hệ qua link bài/trang gốc (luật D11)."""
    return any(it.record_id or (it.post_id and it.post.external_source) for it in (pair.item_a, pair.item_b))


def give_consent(pair: MatchPair, user) -> MatchPair:
    """Người dùng đồng ý chia sẻ liên hệ. Khi mọi bên có tác giả đều đồng ý, báo cho admin trung gian.

    Bên kia là bản ghi không có người cung cấp (danh sách mộ…): không có ai để kết nối (luật D11)."""
    if pair.status != MatchPair.Status.NOTIFIED:
        raise ModerationError("Cặp khớp chưa được gửi thông báo.")
    if _has_collected_side(pair):
        raise ModerationError("Bên kia là dữ liệu sưu tầm, không có người trong ứng dụng để kết nối. "
                              "Hãy mở bài/trang gốc hoặc xem hướng dẫn bước tiếp theo.")
    author_a, author_b = _authors(pair)
    if user == author_a:
        pair.consent_a = True
    elif user == author_b:
        pair.consent_b = True
    else:
        raise ModerationError("Bạn không thuộc cặp khớp này.")
    pair.save(update_fields=["consent_a", "consent_b", "updated_at"])
    log_action(user, "pair_consent", pair)
    ready = (author_a is None or pair.consent_a) and (author_b is None or pair.consent_b)
    if ready and not pair.contact_shared_at:
        extra = (" Bên kia là bản ghi nguồn: gọi người cung cấp (SĐT trong bản ghi) hỏi ĐỒNG Ý trước khi chuyển."
                 if _record_sides(pair) else "")
        for staff in User.objects.filter(is_staff=True, is_active=True):
            notify(staff, Notification.Kind.CONTACT, f"Cặp khớp #{pair.pk}: các bên đã đồng ý kết nối",
                   "Vào trang quản trị để chuyển thông tin liên hệ." + extra, match_id=pair.pk)
    return pair


def mark_contact_shared(pair: MatchPair, user, provider_consent: bool = False) -> MatchPair:
    author_a, author_b = _authors(pair)
    if _has_collected_side(pair):
        raise ModerationError("Một bên là dữ liệu sưu tầm: không chuyển liên hệ, người dùng tự liên hệ qua link gốc.")
    if not ((author_a is None or pair.consent_a) and (author_b is None or pair.consent_b)):
        raise ModerationError("Chưa đủ sự đồng ý của các bên.")
    records = _record_sides(pair)
    pair.contact_shared_at = timezone.now()
    pair.save(update_fields=["contact_shared_at", "updated_at"])
    for author in (author_a, author_b):
        if author:
            notify(author, Notification.Kind.CONTACT, "Đã kết nối liên hệ",
                   "Người kiểm duyệt đã chuyển thông tin liên hệ cho hai bên.", match_id=pair.pk)
    log_action(user, "contact_shared", pair, provider_consent=bool(records))
    return pair
