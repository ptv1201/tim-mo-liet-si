"""Áp luật D15 (gộp trùng khi nạp) cho dữ liệu ĐÃ NẠP trước khi có luật.

    python manage.py dedupe_records --cases                       # chọn bản ghi đại diện cho mọi hồ sơ đã gộp
    python manage.py dedupe_records --source "Danh sách mộ liệt sĩ đọc từ ảnh bài đăng"   # đối chiếu trùng một nguồn
    python manage.py dedupe_records --all                         # đối chiếu mọi bản ghi (chậm: ~650.000 dòng)

Chạy lại an toàn: cặp đã chấm không chấm lại, hồ sơ đã gộp không gộp lại.
"""
import time

from django.core.management.base import BaseCommand

from matching import pipeline
from matching.models import Case, MartyrRecord, MatchItem
from matching.services import refresh_primary


class Command(BaseCommand):
    help = "Gộp bản ghi trùng giữa các nguồn đã nạp (luật D15) và chọn bản ghi đại diện cho tìm kiếm"

    def add_arguments(self, parser):
        parser.add_argument("--cases", action="store_true", help="Chọn lại bản ghi đại diện cho mọi hồ sơ")
        parser.add_argument("--source", action="append", default=[], help="Đối chiếu trùng các bản ghi của nguồn này")
        parser.add_argument("--all", action="store_true", help="Đối chiếu trùng mọi bản ghi")

    def handle(self, *args, cases, source, all, **opts):
        t0 = time.time()
        if source or all:
            qs = MatchItem.objects.filter(kind=MatchItem.Kind.RECORD, active=True, death_year__isnull=False)
            if source:
                qs = qs.filter(record__source__in=source)
            ids = list(qs.order_by("pk").values_list("pk", flat=True))
            self.stdout.write(f"Đối chiếu trùng {len(ids):,} bản ghi…")
            st = pipeline.dedupe_on_import(ids, progress=lambda n: self.stdout.write(
                f"  {n:,}/{len(ids):,} ({time.time() - t0:.0f}s)"))
            self.stdout.write(f"Gộp ngay {st['merged']:,}, chờ duyệt {st['pending']:,} (đã xét {st['checked']:,}).")
        if cases:
            n = 0
            for case in Case.objects.filter(items__kind=MatchItem.Kind.RECORD).distinct().iterator():
                refresh_primary(case)
                n += 1
            self.stdout.write(f"Đã chọn bản ghi đại diện cho {n:,} hồ sơ.")
        hidden = MartyrRecord.objects.filter(merged_into__isnull=False).count()
        total = MartyrRecord.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Xong sau {time.time() - t0:.0f}s. {total:,} dòng nguồn -> tìm kiếm hiện {total - hidden:,} "
            f"(ẩn {hidden:,} bản ghi đã gộp vào bản ghi đại diện)."))
