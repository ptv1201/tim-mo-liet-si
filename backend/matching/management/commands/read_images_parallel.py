"""Đọc ảnh bài đăng bằng DeepSeek với nhiều tiến trình song song (mỗi tiến trình một nhóm bài).

    python manage.py read_images_parallel --workers 6
    python manage.py read_images_parallel --workers 6 --min-post 501      # chỉ các bài từ mã 501

Mỗi ảnh mất ~10–20 giây (ảnh danh sách nhiều người), đọc tuần tự hàng nghìn ảnh mất cả ngày; chạy song song rút
ngắn theo số tiến trình. Mỗi tiến trình là lệnh `read_post_images --post ...` riêng, nên ảnh đã đọc vẫn không đọc
lại, và dừng giữa chừng thì chạy lại lệnh này để đọc tiếp. Nhật ký từng tiến trình ở media/logs/read_images_<i>.log.
"""
import subprocess
import sys
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Count, Q

from community.models import Post
from matching.image_reader import VERSION
from matching.models import ImageReading


class Command(BaseCommand):
    help = "Đọc ảnh bài đăng song song nhiều tiến trình"

    def add_arguments(self, parser):
        parser.add_argument("--workers", type=int, default=6)
        parser.add_argument("--min-post", type=int, default=0)

    def handle(self, *args, workers, min_post, **opts):
        done = ImageReading.objects.filter(version=VERSION).values("image_id")
        posts = (Post.objects.filter(pk__gte=min_post)
                 .annotate(todo=Count("images", filter=~Q(images__pk__in=done)))
                 .filter(todo__gt=0).order_by("-todo").values_list("pk", "todo"))
        posts = list(posts)
        total = sum(t for _, t in posts)
        if not posts:
            self.stdout.write("Không còn ảnh nào chưa đọc.")
            return
        # Chia bài cho các tiến trình sao cho số ảnh mỗi tiến trình gần bằng nhau (tham lam: bài lớn trước)
        groups = [[] for _ in range(workers)]
        load = [0] * workers
        for pk, todo in posts:
            i = load.index(min(load))
            groups[i].append(pk)
            load[i] += todo
        log_dir = Path(settings.MEDIA_ROOT) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        self.stdout.write(f"{total} ảnh chưa đọc trong {len(posts)} bài; {workers} tiến trình, mỗi tiến trình ~{max(load)} ảnh")
        procs = []
        for i, g in enumerate(groups):
            if not g:
                continue
            cmd = [sys.executable, "manage.py", "read_post_images"]
            for pk in g:
                cmd += ["--post", str(pk)]
            log = open(log_dir / f"read_images_{i}.log", "w", encoding="utf-8")
            procs.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=settings.BASE_DIR), log))
        start = time.time()
        while any(p.poll() is None for p, _ in procs):
            time.sleep(60)
            read = ImageReading.objects.filter(version=VERSION).count()
            self.stdout.write(f"  {int(time.time() - start) // 60} phút: tổng {read} ảnh đã đọc trong CSDL", ending="\n")
            self.stdout.flush()
        for p, log in procs:
            log.close()
        self.stdout.write(f"Xong sau {int(time.time() - start) // 60} phút; mã thoát: {[p.returncode for p, _ in procs]}")
