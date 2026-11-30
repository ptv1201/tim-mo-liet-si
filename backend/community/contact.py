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

# Chế độ liên hệ của một đối tượng tìm thấy (luật D11).
# Chỉ BÀI CỦA NGƯỜI DÙNG (có tài khoản) mới có nút "Yêu cầu liên hệ". Dữ liệu sưu tầm (bản ghi admin nhập, bài
# nhập từ nhóm Facebook) không có ai trong app để hỏi: chỉ đưa link bài/trang gốc để người tìm tự liên hệ ở đó.
OWNER = "owner"          # bài người dùng đăng trong app: yêu cầu liên hệ -> người đăng đồng ý -> kiểm duyệt chuyển
LINK = "link"            # dữ liệu sưu tầm có link gốc (nguoiduado, chinhsachquandoi, bài/nhóm Facebook)
NONE = "none"            # dữ liệu sưu tầm không có link (danh sách mộ Excel): chỉ hướng dẫn bước tiếp theo
# Giá trị cũ còn trong dữ liệu / app bản trước
EXTERNAL, PROVIDER = "external", "provider"

FB_GROUP_URL = "https://www.facebook.com/groups/{}/"


class ContactError(Exception):
    pass


def clean_fb_url(url: str, group_id: str = "") -> str:
    """Link bài Facebook gọn (bỏ comment_id, mã theo dõi __cft__); không có link bài thì dùng link nhóm."""
    import re
    if m := re.match(r"(https://www\.facebook\.com/groups/[^/?#]+/(?:posts|permalink)/\d+)", url or ""):
        return m.group(1) + "/"
    if url:
        return url.split("?")[0]
    return FB_GROUP_URL.format(group_id) if group_id else ""


def is_post_link(url: str) -> bool:
    """Link trỏ đúng bài (không phải trang nhóm)."""
    return "/posts/" in (url or "") or "/permalink/" in (url or "")


def record_contact_mode(rec) -> str:
    return LINK if rec.source_url else NONE


def post_contact_mode(post) -> str:
    if not post.external_source:
        return OWNER
    return LINK if post.external_url else NONE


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
        if u.pk == req.requester_id:
            continue  # người gửi là kiểm duyệt viên: không tự giao việc cho mình
        notify(u, Notification.Kind.CONTACT, f"Yêu cầu liên hệ #{req.pk} cần chuyển",
               f"Về: {req.target_title[:120]}", contact_request_id=req.pk, mod_tab="contacts")


def _user_contact(user, given: str = "") -> str:
    """Liên hệ của một tài khoản: cái họ tự ghi khi gửi yêu cầu / trong bài, nếu không thì SĐT hồ sơ, rồi email."""
    prof = getattr(user, "profile", None)
    name = getattr(prof, "display_name", "") or user.username
    how = (given or "").strip() or getattr(prof, "phone", "") or user.email
    return f"{name}: {how}" if how else name


def shared_contact(req: ContactRequest, viewer) -> str:
    """Liên hệ của BÊN KIA mà người xem nhận được sau khi kiểm duyệt đã chuyển (hai bên đã đồng ý).

    Trước khi chuyển: luôn rỗng (API người dùng không bao giờ lộ số điện thoại).
    """
    if req.status != ContactRequest.Status.FORWARDED:
        return ""
    if viewer.pk == req.requester_id:
        if req.post_id and not req.post.external_source:
            return _user_contact(req.post.author, req.post.contact_info)
        if req.record_id:
            r = req.record
            return ", ".join(x for x in (r.provider_name, r.provider_phone, r.provider_address) if x)
        return ""  # bài nhập từ Facebook: cách liên hệ do kiểm duyệt ghi trong ghi chú
    if req.post_id and req.post.author_id == viewer.pk:
        return _user_contact(req.requester, req.requester_contact)
    return ""


def create_request(user, *, post: Post | None = None, record=None, message: str, my_contact: str = "",
                   relation: str = "relative", kind: str = "contact") -> ContactRequest:
    message = (message or "").strip()
    if not message:
        raise ContactError("Hãy viết vài dòng: bạn là ai, vì sao muốn liên hệ.")
    if (post is None) == (record is None):
        raise ContactError("Cần chọn đúng một bài đăng hoặc một bản ghi.")
    if record is not None or post.external_source:
        raise ContactError("Đây là dữ liệu sưu tầm, không có người trong ứng dụng để kết nối. "
                           "Hãy mở bài/trang gốc để liên hệ trực tiếp với người đăng ở đó.")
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
    if action == "forwarded" and req.post_id and req.post.external_source and not note:
        raise ContactError("Bài nhập từ Facebook không có tài khoản người đăng: ghi cách liên hệ đã thống nhất "
                           "với người đăng (VD số họ cho phép chuyển) vào ghi chú.")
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
        to_requester = shared_contact(req, req.requester) or req.mod_note
        notify(req.requester, Notification.Kind.CONTACT, "Đã kết nối liên hệ",
               f"Về “{req.target_title[:100]}”. Liên hệ: {to_requester or 'xem ghi chú của người kiểm duyệt'}"
               + (f". Ghi chú: {req.mod_note}" if req.mod_note and req.mod_note != to_requester else "")
               + ". Không chuyển tiền cho bất kỳ ai.", contact_request_id=req.pk)
        if req.post_id and not req.post.external_source:
            notify(req.post.author, Notification.Kind.CONTACT, "Đã kết nối liên hệ",
                   f"Người muốn liên hệ về bài “{req.post.title[:80]}”: {shared_contact(req, req.post.author)}. "
                   "Không chuyển tiền cho bất kỳ ai.", contact_request_id=req.pk)
    else:
        notify(req.requester, Notification.Kind.CONTACT, "Yêu cầu liên hệ đã đóng",
               f"Lý do: {req.mod_note}", contact_request_id=req.pk)
    return req
