"""Chuẩn hóa link gốc của bài nhập từ nhóm Facebook (luật D11: dữ liệu sưu tầm chỉ để link bài gốc).

    python manage.py fix_facebook_links            # xem trước
    python manage.py fix_facebook_links --apply    # ghi

- Link bài có mã theo dõi (?comment_id=…&__cft__=…) -> link bài gọn .../groups/<nhóm>/posts/<mã bài>/
- Bài crawler không lấy được link -> link nhóm (https://www.facebook.com/groups/<NhomID>/), lấy NhomID từ posts.csv
- Bản ghi "đọc từ ảnh bài Facebook" nhận cùng link với bài chứa ảnh.
Chạy lại nhiều lần không sao.
"""
import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from community.contact import clean_fb_url, is_post_link
from community.models import Post


class Command(BaseCommand):
    help = "Chuẩn hóa link bài gốc Facebook; bài thiếu link dùng link nhóm"

    def add_arguments(self, parser):
        parser.add_argument("--csv", default=str(Path(settings.BASE_DIR).parent / "crawl_data" / "facebook" / "posts.csv"))
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, csv: str, apply: bool, **opts):
        import csv as csvmod
        from matching.image_reader import LIST_SOURCE
        from matching.models import MartyrRecord
        groups = {}
        if Path(csv).exists():
            with open(csv, encoding="utf-8-sig") as f:
                groups = {r["MaBai"]: r.get("NhomID") or "" for r in csvmod.DictReader(f)}
        changed = {"post_link": 0, "group_link": 0, "unchanged": 0, "no_group": 0}
        urls = {}
        for p in Post.objects.exclude(external_source=""):
            new = clean_fb_url(p.external_url, groups.get(p.external_ref, ""))
            urls[p.pk] = new
            if new == p.external_url:
                changed["unchanged"] += 1
                continue
            if not new:
                changed["no_group"] += 1
                continue
            changed["post_link" if is_post_link(new) else "group_link"] += 1
            if apply:
                Post.objects.filter(pk=p.pk).update(external_url=new[:500])
        n_rec = 0
        for rec in MartyrRecord.objects.filter(source=LIST_SOURCE).only("pk", "raw", "source_url"):
            new = urls.get((rec.raw or {}).get("post_id"), rec.source_url)
            if new and new != rec.source_url:
                n_rec += 1
                if apply:
                    MartyrRecord.objects.filter(pk=rec.pk).update(source_url=new[:500])
        self.stdout.write(f"Bài: gọn lại link bài {changed['post_link']}, thêm link nhóm {changed['group_link']}, "
                          f"giữ nguyên {changed['unchanged']}, không tìm được nhóm {changed['no_group']}. "
                          f"Bản ghi đọc từ ảnh cập nhật link: {n_rec}."
                          + ("" if apply else " (xem trước — thêm --apply để ghi)"))
