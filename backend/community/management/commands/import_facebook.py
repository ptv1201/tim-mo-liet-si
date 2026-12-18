"""Nhập bài đăng từ nhóm Facebook (CSV + ảnh do crawler/crawl_facebook_group.py tạo) thành bài CHỜ KIỂM DUYỆT.

    python manage.py import_facebook ../crawl_data/facebook
    python manage.py import_facebook ../crawl_data/facebook --dry-run

- Mọi bài vào trạng thái "chờ kiểm duyệt": chỉ hiện công khai và vào so khớp sau khi kiểm duyệt viên duyệt.
- Bài đứng tên một tài khoản hệ thống đại diện cho nhóm (không đăng nhập được); không có tên/link người đăng thật.
- Nội dung đã được crawler che số điện thoại/email; lệnh này che thêm một lần nữa cho chắc.
- Tự trích họ tên, năm sinh, năm hy sinh, quê… bằng luật (matching.extract.rule_extract) để kiểm duyệt viên dễ đọc;
  sau khi duyệt, pipeline so khớp sẽ trích đầy đủ từ toàn văn.
- Đoán loại bài (tìm mộ / cung cấp thông tin) theo từ khóa; kiểm duyệt viên sửa lại nếu sai.
- Chạy lại được: bài đã nhập (theo mã bài nguồn) được bỏ qua.
"""
import csv
import re
import shutil
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from community.contact import clean_fb_url
from community.models import Post, PostImage, Profile, ProviderRole, ReviewStatus
from matching.extract import rule_extract
from matching.normalize import norm, redact_pii

User = get_user_model()
SYSTEM_USER = "facebook-import@system.local"

# Từ khóa để đoán loại bài (đã bỏ dấu)
SEEKING_HINTS = ("tim mo", "tim kiem", "tim thong tin", "tim lai", "mong tim", "nho", "giup", "ai biet",
                 "ai co thong tin", "chua tim", "gia dinh dang tim", "tha thiet", "nhan tim")
PROVIDING_HINTS = ("chia se hinh anh", "danh sach liet si", "an tang tai", "bia mo", "da quy tap", "da tim thay",
                   "nghia trang liet si", "hanh trinh", "ket noi thanh cong", "don hai cot", "gui phan mo")


# "Tìm thân nhân liệt sĩ" = người đã biết mộ đang tìm gia đình -> bài CUNG CẤP thông tin
FINDING_FAMILY = ("tim than nhan", "tim gia dinh liet si", "tim nguoi than cua liet si", "than nhan lien he")


def guess_kind(text: str) -> str:
    n = " " + norm(text)[:1500] + " "
    if any(" " + k in n for k in FINDING_FAMILY):
        return Post.Kind.PROVIDING
    # Bài đăng danh sách mộ theo nghĩa trang ("NTLS TỈNH LONG AN – PHẦN 2 (Danh sách 3523 liệt sĩ…)"): cung cấp
    # thông tin, dù nội dung có chữ "tìm" (lời kêu gọi thân nhân tìm đến)
    head = n[:300]
    if " danh sach " in n and (" ntls " in head or " nghia trang " in head or " liet si " in head):
        return Post.Kind.PROVIDING
    # Bài chỉ có tên nghĩa trang kèm album ảnh mộ ("NTLS CAM LỘ - QUẢNG TRỊ")
    if n.startswith((" ntls ", " nghia trang ")):
        return Post.Kind.PROVIDING
    s = sum(n.count(" " + k) for k in SEEKING_HINTS)
    p = sum(n.count(" " + k) for k in PROVIDING_HINTS)
    return Post.Kind.PROVIDING if p > s else Post.Kind.SEEKING


def make_title(text: str, idx: str) -> str:
    for line in (text or "").splitlines():
        line = re.sub(r"\s+", " ", line).strip(" .-–:")
        if len(line) >= 8:
            return (line[:117] + "…") if len(line) > 120 else line
    return f"Bài từ nhóm Facebook (#{idx}, chỉ có ảnh)"


def system_user(group_name: str):
    u, created = User.objects.get_or_create(username=SYSTEM_USER, defaults={"email": "", "is_active": False})
    if created:
        u.set_unusable_password()
        u.save()
    Profile.objects.update_or_create(user=u, defaults={"display_name": group_name[:80], "role": ProviderRole.OTHER})
    return u


class Command(BaseCommand):
    help = "Nhập bài từ nhóm Facebook thành bài chờ kiểm duyệt"

    def add_arguments(self, parser):
        parser.add_argument("folder", help="Thư mục chứa posts.csv và images/")
        parser.add_argument("--group-name", default="Nhóm FB: Hỗ trợ gia đình tìm thông tin mộ liệt sĩ")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--refresh", action="store_true",
                            help="Trích lại họ tên/năm/quê cho các bài đã nhập mà còn CHỜ DUYỆT (sau khi sửa luật trích xuất)")

    def refresh(self, source: str):
        n = 0
        for post in Post.objects.filter(external_source=source, review_status=ReviewStatus.PENDING):
            ent = rule_extract(post.body)
            post.martyr_name = (ent.get("name") or "")[:120]
            post.birth_year, post.death_year = ent.get("birth_year"), ent.get("death_year")
            post.hometown_province = (ent.get("hometown") or "")[:100]
            post.cemetery = (ent.get("cemetery") or "")[:200]
            post.kind = guess_kind(post.body)
            post.save()
            n += 1
        named = Post.objects.filter(external_source=source).exclude(martyr_name="").count()
        self.stdout.write(self.style.SUCCESS(f"Đã trích lại {n} bài chờ duyệt; {named} bài có họ tên liệt sĩ."))

    def handle(self, folder, group_name, dry_run, refresh, **_):
        if refresh:
            return self.refresh(f"Facebook – {group_name}")
        base = Path(folder)
        csv_path = base / "posts.csv"
        if not csv_path.exists():
            raise CommandError(f"Không thấy {csv_path}")
        with csv_path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        source = f"Facebook – {group_name}"
        existing = set(Post.objects.filter(external_source=source).values_list("external_ref", flat=True))
        todo = [r for r in rows if r["MaBai"] not in existing]
        kinds = {Post.Kind.SEEKING: 0, Post.Kind.PROVIDING: 0}
        named = 0
        for r in todo:
            kinds[guess_kind(r["NoiDung"])] += 1
            named += bool(rule_extract(r["NoiDung"]).get("name"))
        self.stdout.write(f"{len(rows)} bài trong file, {len(existing)} đã nhập trước, {len(todo)} bài mới. "
                          f"Đoán loại: {kinds[Post.Kind.SEEKING]} tìm mộ, {kinds[Post.Kind.PROVIDING]} cung cấp; "
                          f"trích được họ tên ở {named} bài.")
        if dry_run or not todo:
            return

        author = system_user(group_name)
        media_dir = Path(settings.MEDIA_ROOT) / "posts" / "facebook"
        media_dir.mkdir(parents=True, exist_ok=True)
        n_posts = n_imgs = 0
        for r in todo:
            text = redact_pii(r["NoiDung"] or "").strip()
            ent = rule_extract(text)
            with transaction.atomic():
                post = Post(
                    author=author, kind=guess_kind(text), title=make_title(text, r["ThuTu"]), body=text,
                    poster_role=ProviderRole.OTHER, review_status=ReviewStatus.PENDING,
                    review_note="Nhập tự động từ nhóm Facebook: kiểm tra loại bài, họ tên, quê quán trước khi duyệt.",
                    martyr_name=(ent.get("name") or "")[:120],
                    birth_year=ent.get("birth_year"), death_year=ent.get("death_year"),
                    hometown_province=(ent.get("hometown") or "")[:100],
                    cemetery=(ent.get("cemetery") or "")[:200],
                    external_source=source, external_ref=r["MaBai"],
                    # Link bài gọn (bỏ mã theo dõi); crawler không lấy được link bài thì dùng link nhóm
                    external_url=clean_fb_url(r.get("LinkBai") or "", r.get("NhomID") or "")[:500],
                )
                post.save()
                # Ghi đè created_at không cần: thứ tự nhập = thứ tự mới nhất trên nhóm
                for fn in filter(None, (r.get("TepAnh") or "").split(";")):
                    src = base / "images" / fn
                    if not src.exists():
                        continue
                    shutil.copy2(src, media_dir / fn)
                    PostImage.objects.create(post=post, image=f"posts/facebook/{fn}")
                    n_imgs += 1
            n_posts += 1
        self.stdout.write(self.style.SUCCESS(
            f"Đã nhập {n_posts} bài (chờ kiểm duyệt) và {n_imgs} ảnh. "
            "Kiểm duyệt viên duyệt trong app (🛡 Duyệt) hoặc /admin/; bài được duyệt sẽ vào kho tìm kiếm và so khớp."
        ))
