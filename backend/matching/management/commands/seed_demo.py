"""Tạo dữ liệu mẫu để thử app và trang kiểm duyệt (KHÔNG dùng trên production).

    python manage.py seed_demo
Tài khoản admin mẫu: admin@demo.vn / mật khẩu in ra màn hình.
"""
import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from community.models import Comment, Post, Profile
from matching import pipeline
from matching.models import MartyrRecord

User = get_user_model()
DEMO_USERS = ["thannhan@demo.vn", "tinhnguyen@demo.vn"]
DEMO_SOURCE = "Dữ liệu mẫu"


def _user(email, name, staff=False, password=None):
    u, created = User.objects.get_or_create(username=email, defaults={"email": email, "is_staff": staff, "is_superuser": staff})
    if created:
        u.set_password(password or secrets.token_urlsafe(12))
        u.save()
        Profile.objects.create(user=u, display_name=name, accepted_terms_at=timezone.now())
    return u, created


class Command(BaseCommand):
    help = "Tạo dữ liệu mẫu"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-admin-password", action="store_true",
            help="Đặt mật khẩu mới cho admin@demo.vn và in ra màn hình",
        )
        parser.add_argument(
            "--remove", action="store_true",
            help="Xóa bài, người dùng và bản ghi MẪU (giữ admin@demo.vn và toàn bộ dữ liệu thật)",
        )

    def handle(self, *args, **opts):
        if opts["remove"]:
            users = User.objects.filter(username__in=DEMO_USERS)
            n_posts = Post.objects.filter(author__in=users).count()
            n_rec, _ = MartyrRecord.objects.filter(source=DEMO_SOURCE).delete()
            users.delete()  # bài, bình luận, thông báo của họ bị xóa theo
            self.stdout.write(self.style.SUCCESS(f"Đã xóa {n_posts} bài mẫu, {len(DEMO_USERS)} người dùng mẫu và bản ghi mẫu."))
            return
        pw = secrets.token_urlsafe(9)
        admin, created = _user("admin@demo.vn", "Quản trị", staff=True, password=pw)
        if not created and opts["reset_admin_password"]:
            admin.set_password(pw)
            admin.is_staff = admin.is_superuser = admin.is_active = True
            admin.save()
            created = True
        if created:
            self.stdout.write(self.style.WARNING(f"Tài khoản kiểm duyệt: admin@demo.vn / mật khẩu: {pw}"))
        else:
            self.stdout.write("Admin mẫu đã tồn tại. Chạy lại với --reset-admin-password để lấy mật khẩu mới.")
        if opts["reset_admin_password"]:
            return  # chỉ đặt lại mật khẩu, KHÔNG tạo lại bài/người dùng/bản ghi mẫu
        a, _ = _user("thannhan@demo.vn", "Gia đình bác An", password="demo-matkhau-1")
        b, _ = _user("tinhnguyen@demo.vn", "Nhóm tình nguyện Trường Sơn", password="demo-matkhau-2")
        if Post.objects.filter(author=a).exists():
            self.stdout.write("Đã có dữ liệu mẫu.")
            return
        Post.objects.create(
            review_status="approved", author=a, kind="seeking", title="Tìm mộ bác Nguyễn Văn An, quê Hải Hậu, Nam Định",
            body="Bác tôi nhập ngũ năm 1968, thư cuối gửi về năm 1971 từ chiến trường Quảng Trị.",
            martyr_name="Nguyễn Văn An", aliases="An Nguyễn", birth_year=1950, enlist_year=1968, death_year=1972,
            hometown_commune="Hải Anh", hometown_district="Hải Hậu", hometown_province="Nam Định",
            father_name="Nguyễn Văn Bảy", unit="Trung đoàn 24, Sư đoàn 304", death_place="Quảng Trị",
        )
        give = Post.objects.create(
            review_status="approved", author=b, kind="providing", title="Ảnh bia mộ tại Nghĩa trang Trường Sơn, khu tỉnh Nam Hà",
            body="Bia ghi: Liệt sĩ Nguyễn Văn An, sinh năm 1951, quê Hải Hậu, Hà Nam Ninh, đơn vị E24, hy sinh 1972.",
            cemetery="Nghĩa trang Liệt sĩ Quốc gia Trường Sơn", grave_location="Khu Nam Hà, hàng 4, mộ số 12",
            inscription="Liệt sĩ Nguyễn Văn An – SN 1951 – Hải Hậu – HS 1972",
        )
        Post.objects.create(
            review_status="approved", author=a, kind="seeking", title="Tìm thông tin liệt sĩ Trần Văn Bình",
            martyr_name="Trần Văn Bình", birth_year=1949, hometown_province="Thái Bình", unit="E95",
        )
        Comment.objects.create(post=give, author=a, body="Xin cảm ơn nhóm, gia đình sẽ liên hệ qua ban quản trị.")
        Post.objects.create(
            review_status="approved", author=b, kind="providing", title="Mộ cần tìm thân nhân – cần chuyển khoản phí",
            body="Tôi biết mộ, chuyển khoản 2 triệu đặt cọc sẽ chỉ chỗ.", martyr_name="Lê Văn Tâm",
        )
        MartyrRecord.objects.get_or_create(
            source="Dữ liệu mẫu", source_ref="demo-1",
            defaults=dict(full_name="Trần Văn Bình", birth_year=1949, hometown="xã Vũ Thắng, huyện Kiến Xương, tỉnh Thái Bình",
                          unit="Trung đoàn 95", death_year=1970, cemetery="Nghĩa trang Đường 9", grave_location="Khu C, mộ 33"),
        )
        self.stdout.write(str(pipeline.run()))
        self.stdout.write(self.style.SUCCESS("Đã tạo dữ liệu mẫu."))
