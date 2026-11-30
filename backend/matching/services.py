"""Các thao tác của người kiểm duyệt. Mọi thao tác đều ghi AuditLog."""
from django.contrib.auth import get_user_model
from django.db import transaction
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


def _attach(case: Case, item: MatchItem, pair: MatchPair, user):
    item.case = case
    item.dirty = True  # tìm lại ứng viên với hồ sơ gộp của case
    item.save(update_fields=["case", "dirty"])
    CaseMember.objects.update_or_create(
        item=item, defaults={"case": case, "confidence": pair.score, "confirmed_by": user, "via_pair": pair}
    )


@transaction.atomic
def merge_into_case(pair: MatchPair, user) -> Case:
    a, b = pair.item_a, pair.item_b
    if a.case_id and b.case_id and a.case_id != b.case_id:
        keep, drop = sorted([a.case, b.case], key=lambda c: -c.items.count())
        for it in list(drop.items.all()):
            it.case = keep
            it.dirty = True
            it.save(update_fields=["case", "dirty"])
        CaseMember.objects.filter(case=drop).update(case=keep)
        log_action(user, "case_merge", keep, merged_case=drop.pk)
        drop.delete()
        case = keep
    else:
        case = a.case or b.case or Case.objects.create(title=(a.norm_name or b.norm_name or "chưa rõ tên").title())
    for it in (a, b):
        if it.case_id != case.pk or not hasattr(it, "membership"):
            _attach(case, it, pair, user)
    # Các thành viên khác của case cũng cần quét lại vì hồ sơ gộp đã đổi
    case.items.update(dirty=True)
    case.summary = _case_summary(case)
    case.save()
    return case


def approve(pair: MatchPair, user, note: str = "") -> MatchPair:
    if pair.status not in (MatchPair.Status.PENDING, MatchPair.Status.AUTO_LOW, MatchPair.Status.REJECTED):
        raise ModerationError("Cặp này đã được duyệt hoặc đã gửi thông báo.")
    with transaction.atomic():
        pair.status = MatchPair.Status.APPROVED
        pair.reviewed_by, pair.reviewed_at = user, timezone.now()
        if note:
            pair.review_note = note
        pair.save()
        case = merge_into_case(pair, user)
        log_action(user, "pair_approve", pair, case=case.pk, score=pair.score, note=note)
    return pair


def reject(pair: MatchPair, user, note: str = "") -> MatchPair:
    if pair.status == MatchPair.Status.NOTIFIED:
        raise ModerationError("Đã gửi thông báo cho thân nhân, không thể từ chối.")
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
