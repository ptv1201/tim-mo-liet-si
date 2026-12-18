"""Duyệt hàng loạt bài nhập từ nguồn ngoài (nhóm Facebook) đang chờ duyệt, TRỪ bài không có thông tin.

    python manage.py approve_imported_posts                  # xem trước
    python manage.py approve_imported_posts --apply --actor admin@demo.vn

"Không có thông tin" = phần chữ dưới 60 ký tự, bộ trích xuất không tìm thấy họ tên, năm hay đơn vị nào, VÀ
không ảnh nào của bài đọc được thông tin liệt sĩ (DeepSeek, luật D12). Bài chỉ có ảnh mà ảnh đọc được (giấy báo
tử, bia mộ…) thì vẫn duyệt. Bài không có thông tin được giữ ở trạng thái chờ duyệt để người xem.
Mỗi bài duyệt được ghi AuditLog "post_approve" kèm ghi chú duyệt hàng loạt.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from community.models import Post, ReviewStatus
from matching.extract import rule_extract
from matching.services import log_action

User = get_user_model()
NOTE = "Duyệt hàng loạt bài nhập từ nhóm Facebook (đã loại bài không có thông tin trong chữ lẫn ảnh)."


def image_only(post: Post) -> bool:
    """Bài không có thông tin dùng được: chữ quá ít, không trích được gì, và không ảnh nào đọc ra thông tin."""
    from matching.models import ImageReading
    if ImageReading.objects.filter(image__post=post, useful=True).exists():
        return False
    text = (post.body or "").strip()
    if "chỉ có ảnh" in post.title:
        return True
    ent = rule_extract(post.title + "\n" + text)
    has_info = ent.get("name") or ent.get("birth_year") or ent.get("death_year") or ent.get("units")
    return len(text) < 60 and not has_info


class Command(BaseCommand):
    help = "Duyệt bài nhập từ nguồn ngoài đang chờ, trừ bài chỉ có ảnh"

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--actor", default="", help="Email người duyệt ghi vào nhật ký")

    def handle(self, *args, apply, actor, **opts):
        qs = Post.objects.filter(review_status=ReviewStatus.PENDING).exclude(external_source="")
        keep, approve = [], []
        for p in qs:
            (keep if image_only(p) else approve).append(p)
        self.stdout.write(f"Đang chờ: {len(keep) + len(approve)}; sẽ duyệt: {len(approve)}; "
                          f"giữ lại (chỉ có ảnh): {len(keep)}")
        if not apply:
            self.stdout.write(self.style.WARNING("Chỉ xem trước. Thêm --apply để duyệt."))
            return
        user = User.objects.filter(username=actor).first() if actor else None
        if actor and user is None:
            raise CommandError(f"Không có tài khoản {actor}")
        now = timezone.now()
        with transaction.atomic():
            for p in approve:
                p.review_status, p.reviewed_by, p.reviewed_at, p.review_note = ReviewStatus.APPROVED, user, now, NOTE
                p.save()  # cập nhật updated_at -> lượt quét sau dựng lại hồ sơ so khớp của bài
                log_action(user, "post_approve", p, note=NOTE, bulk=True)
        self.stdout.write(self.style.SUCCESS(f"Đã duyệt {len(approve)} bài."))
