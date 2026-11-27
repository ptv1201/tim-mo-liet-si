"""Yêu cầu liên hệ từ kết quả tìm kiếm (luật D10).

Luồng với BÀI ĐĂNG (tác giả có tài khoản):
  người tìm gửi yêu cầu → người đăng nhận thông báo, đồng ý / từ chối
  → (đồng ý) người kiểm duyệt nhận việc, chuyển liên hệ cho hai bên → hai bên được báo
Luồng với BẢN GHI NGUỒN hoặc bài nhập từ nhóm Facebook (không có tác giả thật trong hệ thống):
  người tìm gửi yêu cầu → người kiểm duyệt (thấy liên hệ riêng tư trong bản ghi / link bài gốc) liên hệ
  ngoài hệ thống → đánh dấu đã chuyển hoặc đóng (có lý do) → người tìm được báo

Chống thu thập số điện thoại hàng loạt: tối đa DAILY_LIMIT yêu cầu mỗi ngày mỗi người, mỗi đối tượng chỉ một
yêu cầu đang mở, và API người dùng không bao giờ trả số điện thoại.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from matching.services import log_action

from .models import ContactRequest, Notification, Post
from .notify import notify
from .roles import ADMIN_GROUP, MODERATOR_GROUP

User = get_user_model()
DAILY_LIMIT = 5
OPEN = [ContactRequest.Status.WAITING_OWNER, ContactRequest.Status.WAITING_MOD]

# Chế độ liên hệ của một đối tượng tìm thấy (luật D11)
OWNER = "owner"          # bài đăng có tài khoản người đăng: hỏi người đăng trong app
EXTERNAL = "external"    # bài nhập từ Facebook: kiểm duyệt nhắn tác giả qua link bài gốc, xin đồng ý
PROVIDER = "provider"    # bản ghi có SĐT/địa chỉ người cung cấp: kiểm duyệt gọi hỏi đồng ý
NONE = "none"            # bản ghi không có ai để liên hệ: chỉ hướng dẫn bước tiếp theo + hỗ trợ xác minh


class ContactError(Exception):
    pass


def record_contact_mode(rec) -> str:
    return PROVIDER if (rec.provider_phone or rec.provider_address) else NONE


def post_contact_mode(post) -> str:
    return EXTERNAL if post.external_source else OWNER


def next_steps(rec) -> list[str]:
    """Việc thân nhân tự làm được khi bản ghi chỉ có thông tin mộ, không có người để kết nối."""
    steps = []
    if rec.cemetery:
        where = rec.cemetery + (f" – {rec.grave_location}" if rec.grave_location else "")
        steps.append(f"Mộ được ghi ở: {where}.")
        steps.append(f"Liên hệ ban quản lý {rec.cemetery} để xác nhận vị trí mộ và thông tin trên bia.")
    else:
        steps.append("Bản ghi chưa có nơi an táng: thông tin chỉ giúp đối chiếu họ tên, quê, đơn vị.")
    steps.append("Liên hệ UBND xã/phường nơi có nghĩa trang hoặc Sở Nội vụ tỉnh (cơ quan quản lý người có công "
                 "từ 2025) để đối chiếu hồ sơ liệt sĩ.")
    steps.append("Mang theo giấy báo tử, Bằng Tổ quốc ghi công (nếu có) để đối chiếu.")
    steps.append("Nếu bia mộ không đủ thông tin, hỏi Sở Nội vụ về thủ tục giám định ADN hài cốt liệt sĩ.")
    if rec.source_url:
        steps.append(f"Xem bản gốc: {rec.source_url}")
    steps.append("Bản ghi CHƯA XÁC MINH. Không trả tiền cho bất kỳ ai hứa chỉ mộ.")
    return steps


def moderators():
    return User.objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(groups__name__in=[MODERATOR_GROUP, ADMIN_GROUP])).distinct()


def _notify_mods(req: ContactRequest):
    for u in moderators():
        notify(u, Notification.Kind.CONTACT, f"Yêu cầu liên hệ #{req.pk} cần chuyển",
               f"Về: {req.target_title[:120]}", contact_request_id=req.pk)


def create_request(user, *, post: Post | None = None, record=None, message: str, my_contact: str = "",
                   relation: str = "relative", kind: str = "contact") -> ContactRequest:
    message = (message or "").strip()
    if not message:
        raise ContactError("Hãy viết vài dòng: bạn là ai, vì sao muốn liên hệ.")
    if (post is None) == (record is None):
        raise ContactError("Cần chọn đúng một bài đăng hoặc một bản ghi.")
    if post is not None:
        if not post.is_public:
            raise ContactError("Bài này chưa được duyệt hoặc đã ẩn.")
        if post.author_id == user.pk:
            raise ContactError("Đây là bài của chính bạn.")
    since = timezone.now() - timedelta(days=1)
    if ContactRequest.objects.filter(requester=user, created_at__gte=since).count() >= DAILY_LIMIT:
        raise ContactError(f"Mỗi ngày chỉ gửi được {DAILY_LIMIT} yêu cầu liên hệ. Vui lòng thử lại sau.")
    if ContactRequest.objects.filter(requester=user, status__in=OPEN, post=post, record=record).exists():
        raise ContactError("Bạn đã gửi yêu cầu cho mục này, đang chờ xử lý.")
    # Bản ghi không có người cung cấp: không có ai để kết nối, chỉ có thể nhờ hỗ trợ xác minh (luật D11)
    if kind not in ContactRequest.Kind.values or post is not None:
        kind = ContactRequest.Kind.CONTACT
    if record is not None and record_contact_mode(record) == NONE:
        kind = ContactRequest.Kind.VERIFY
    to_owner = post is not None and not post.external_source
    req = ContactRequest.objects.create(kind=kind,
        requester=user, post=post, record=record, message=message[:500], requester_contact=(my_contact or "")[:200],
        relation=relation or "relative",
        status=ContactRequest.Status.WAITING_OWNER if to_owner else ContactRequest.Status.WAITING_MOD,
    )
    log_action(user, "contact_request", req)
    if to_owner:
        notify(post.author, Notification.Kind.CONTACT, "Có người muốn liên hệ về bài của bạn",
               f"Về bài “{post.title[:100]}”. Lời nhắn: {message[:200]}. Bạn có đồng ý để người kiểm duyệt "
               "chuyển liên hệ cho hai bên không? Không bao giờ chuyển tiền cho người lạ.",
               actor=user, contact_request_id=req.pk, post_id=post.pk)
    else:
        _notify_mods(req)
    return req


def owner_respond(req: ContactRequest, user, accept: bool) -> ContactRequest:
    if not req.post_id or req.post.author_id != user.pk:
        raise ContactError("Bạn không phải người đăng bài này.")
    if req.status != ContactRequest.Status.WAITING_OWNER:
        raise ContactError("Yêu cầu này đã được trả lời.")
    req.owner_responded_at = timezone.now()
    req.status = ContactRequest.Status.WAITING_MOD if accept else ContactRequest.Status.DECLINED
    req.save(update_fields=["status", "owner_responded_at", "updated_at"])
    log_action(user, "contact_accept" if accept else "contact_decline", req)
    if accept:
        _notify_mods(req)
    else:
        notify(req.requester, Notification.Kind.CONTACT, "Người đăng chưa muốn kết nối",
               f"Về “{req.target_title[:100]}”. Bạn vẫn có thể bình luận công khai dưới bài.",
               contact_request_id=req.pk)
    return req


def needs_provider_consent(req: ContactRequest) -> bool:
    """Người cung cấp không có tài khoản thì kiểm duyệt phải hỏi và được họ đồng ý trước khi chuyển số."""
    return req.record_id is not None or (req.post_id is not None and bool(req.post.external_source))


def mod_act(req: ContactRequest, user, action: str, note: str = "", provider_consent: bool = False) -> ContactRequest:
    if req.status != ContactRequest.Status.WAITING_MOD:
        raise ContactError("Yêu cầu không ở trạng thái chờ kiểm duyệt.")
    allowed = ("answered", "closed") if req.kind == ContactRequest.Kind.VERIFY else ("forwarded", "closed")
    if action not in allowed:
        raise ContactError(f"action phải là {' hoặc '.join(allowed)}.")
    note = (note or "").strip()
    if action in ("closed", "answered") and not note:
        raise ContactError("Cần ghi lý do đóng yêu cầu." if action == "closed"
                           else "Cần ghi kết quả xác minh để gửi cho người hỏi.")
    fields = ["status", "handled_by", "handled_at", "mod_note", "updated_at"]
    if action == "forwarded" and needs_provider_consent(req):
        if not provider_consent:
            raise ContactError("Người cung cấp không có tài khoản: cần gọi/nhắn hỏi và được họ ĐỒNG Ý "
                               "trước khi chuyển liên hệ (gửi provider_consent=true).")
        req.provider_consent_at = timezone.now()
        fields.append("provider_consent_at")
    req.status = ContactRequest.Status(action)
    req.handled_by, req.handled_at, req.mod_note = user, timezone.now(), note[:500]
    req.save(update_fields=fields)
    log_action(user, f"contact_{action}", req, note=req.mod_note, provider_consent=bool(req.provider_consent_at))
    if action == "answered":
        notify(req.requester, Notification.Kind.CONTACT, "Kết quả hỗ trợ xác minh",
               f"Về “{req.target_title[:100]}”: {req.mod_note[:300]}", contact_request_id=req.pk)
    elif action == "forwarded":
        notify(req.requester, Notification.Kind.CONTACT, "Đã kết nối liên hệ",
               f"Người kiểm duyệt đã chuyển liên hệ về “{req.target_title[:100]}”. "
               "Không chuyển tiền cho bất kỳ ai.", contact_request_id=req.pk)
        if req.post_id and not req.post.external_source:
            notify(req.post.author, Notification.Kind.CONTACT, "Đã kết nối liên hệ",
                   "Người kiểm duyệt đã chuyển liên hệ cho hai bên.", contact_request_id=req.pk)
    else:
        notify(req.requester, Notification.Kind.CONTACT, "Yêu cầu liên hệ đã đóng",
               f"Lý do: {req.mod_note}", contact_request_id=req.pk)
    return req
