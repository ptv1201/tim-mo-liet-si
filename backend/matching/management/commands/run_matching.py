"""Chạy quét so khớp. Dùng cron/worker:

    python manage.py run_matching              # chạy một lần (mỗi 15-60 phút)
    python manage.py run_matching --nightly    # quét lại với ngưỡng thấp hơn (ban đêm)
    python manage.py run_matching --full       # dựng lại toàn bộ sau khi đổi cách chuẩn hóa/nhập dữ liệu
    python manage.py run_matching --loop 900   # chạy liên tục, nghỉ 900 giây giữa các lần
"""
import logging
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from matching import pipeline

log = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Trích xuất tăng dần và so khớp bài đăng/bản ghi"

    def add_arguments(self, parser):
        parser.add_argument("--nightly", action="store_true")
        parser.add_argument("--full", action="store_true", help="Dựng lại hồ sơ mọi bài/bản ghi (sau khi đổi chuẩn hóa)")
        parser.add_argument("--loop", type=int, default=0, help="Số giây nghỉ giữa các lần chạy")
        parser.add_argument("--nightly-hour", type=int, default=2, help="Giờ chạy quét đêm khi dùng --loop")
        parser.add_argument("--no-dup-scan", action="store_true",
                            help="Bản ghi mới chỉ so với bài đăng, không dò trùng gần giống giữa các bản ghi (nhanh; "
                                 "dùng sau khi nạp nguồn lớn — trùng chắc chắn đã gộp lúc nạp, luật D15)")
        parser.add_argument("--no-images", action="store_true", help="Không đọc ảnh mới bằng DeepSeek ở lượt này")

    def handle(self, *args, **opts):
        if not opts["loop"]:
            self.stdout.write(str(pipeline.run(nightly=opts["nightly"], full=opts["full"],
                                               dup_scan=not opts["no_dup_scan"], read_images=not opts["no_images"])))
            return
        last_nightly = None
        while True:
            now = timezone.localtime()
            nightly = now.hour == opts["nightly_hour"] and last_nightly != now.date()
            try:
                stats = pipeline.run(nightly=nightly)
                if nightly:
                    last_nightly = now.date()
                self.stdout.write(f"{now:%Y-%m-%d %H:%M} {'[đêm] ' if nightly else ''}{stats}")
            except Exception:
                log.exception("run_matching lỗi; sẽ thử lại lần sau")
            time.sleep(opts["loop"])
