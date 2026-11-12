"""Vai trò hệ thống (khác với vai trò người cung cấp thông tin trong ProviderRole).

- Người dùng: thân nhân, cựu chiến binh, nhân chứng, người quản lý nghĩa trang, tình nguyện viên…
  đăng bài, bình luận, nhận thông báo.
- Kiểm duyệt viên (nhóm "Kiểm duyệt viên"): duyệt bài trước khi vào kho tìm kiếm, xem xét các cặp
  hệ thống gợi ý trùng/liên quan, xử lý báo cáo, xác minh bản ghi.
- Quản trị viên (nhóm "Quản trị viên" hoặc superuser): mọi quyền của kiểm duyệt viên, cộng thêm
  cấp/thu quyền kiểm duyệt và khóa/mở khóa tài khoản đăng thông tin sai hoặc spam.
"""
from rest_framework.permissions import BasePermission

MODERATOR_GROUP = "Kiểm duyệt viên"
ADMIN_GROUP = "Quản trị viên"


def _in_group(user, name: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    cache = getattr(user, "_group_names", None)
    if cache is None:
        cache = set(user.groups.values_list("name", flat=True))
        user._group_names = cache
    return name in cache


def is_admin(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and (user.is_superuser or _in_group(user, ADMIN_GROUP)))


def is_moderator(user) -> bool:
    return is_admin(user) or _in_group(user, MODERATOR_GROUP)


def role_of(user) -> str:
    if is_admin(user):
        return "admin"
    if is_moderator(user):
        return "moderator"
    return "user"


class IsModerator(BasePermission):
    message = "Chỉ kiểm duyệt viên mới thực hiện được thao tác này."

    def has_permission(self, request, view):
        return is_moderator(request.user)


class IsAdmin(BasePermission):
    message = "Chỉ quản trị viên mới thực hiện được thao tác này."

    def has_permission(self, request, view):
        return is_admin(request.user)


def set_moderator(user, enabled: bool):
    """Cấp/thu quyền kiểm duyệt. is_staff để người kiểm duyệt vào được trang quản trị web."""
    from django.contrib.auth.models import Group
    group, _ = Group.objects.get_or_create(name=MODERATOR_GROUP)
    if enabled:
        user.groups.add(group)
        user.is_staff = True
    else:
        user.groups.remove(group)
        if not user.is_superuser and not user.groups.filter(name=ADMIN_GROUP).exists():
            user.is_staff = False
    user.save(update_fields=["is_staff"])
    user._group_names = None
