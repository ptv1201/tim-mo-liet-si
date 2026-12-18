"""Tải file danh sách được chia sẻ trong bài (Google Sheets, Drive, .xlsx/.csv) và file người đăng tải lên,
rồi nạp nếu có danh sách liệt sĩ (matching/attachments.py, luật D13).

    python manage.py fetch_post_files                 # mọi bài đã duyệt
    python manage.py fetch_post_files --post 211      # một bài
    python manage.py fetch_post_files --list          # xem các file đã có và trạng thái
    python manage.py fetch_post_files --retry         # thử lại file lỗi / chưa có ích
    python manage.py fetch_post_files --reprocess --post 211   # đọc lại file đã nạp (không tải lại)

File lưu ở MEDIA_ROOT/post_files/ (mặc định backend/media/post_files/).
"""
import json

from django.core.management.base import BaseCommand

from community.models import PostFile
from matching import attachments


class Command(BaseCommand):
    help = "Tải và nạp file danh sách liệt sĩ đính kèm / chia sẻ trong bài đăng"

    def add_arguments(self, parser):
        parser.add_argument("--post", type=int, action="append")
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--list", action="store_true")
        parser.add_argument("--retry", action="store_true")
        parser.add_argument("--reprocess", action="store_true", help="Đọc lại cả file đã nạp (sau khi đổi cách đọc)")

    def handle(self, *args, post, limit, list, retry, reprocess, **opts):
        if list:
            for pf in PostFile.objects.select_related("post").order_by("pk"):
                self.stdout.write(f"#{pf.pk} bài #{pf.post_id} [{pf.get_status_display()}] {pf.original_name or pf.url}"
                                  f" → {pf.file.name or '(chưa tải)'} | {pf.note}")
            return
        if retry or reprocess:
            sts = [PostFile.Status.ERROR, PostFile.Status.NOT_USEFUL] + ([PostFile.Status.IMPORTED] if reprocess else [])
            qs = PostFile.objects.filter(status__in=sts)
            if post:
                qs = qs.filter(post_id__in=post)
            qs.update(status=PostFile.Status.PENDING)
        st = attachments.run(limit=limit or None, post_ids=post)
        self.stdout.write(json.dumps(st, ensure_ascii=False))
        for pf in PostFile.objects.filter(post_id__in=post) if post else []:
            self.stdout.write(f"  #{pf.pk} [{pf.get_status_display()}] {pf.original_name} → {pf.file.name}\n    {pf.note}")
            for s in pf.sheets:
                self.stdout.write(f"    - {s['sheet']}: {s['rows']} dòng, nạp {s.get('imported', 0)}")
