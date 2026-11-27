"""Dựng lại khóa so khớp sau khi đổi cách chuẩn hóa, KHÔNG phải quét lại cả 600.000 bản ghi.

    python manage.py refresh_match_keys --units      # bản ghi có ghi đơn vị (đổi cách đọc phiên hiệu)
    python manage.py refresh_match_keys --posts      # mọi bài đăng
    python manage.py refresh_match_keys --open-pairs # đánh dấu quét lại các mục trong cặp chưa duyệt
    (sau đó: python manage.py run_matching)

Bản ghi nguồn đổi khóa KHÔNG bị đánh dấu "cần quét": bài đăng sẽ tự tìm tới chúng (như khi nhập 600.000 mộ).
Chỉ các mục đang nằm trong cặp chưa duyệt (--open-pairs) mới được chấm lại theo công thức mới.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from community.models import Post
from matching import pipeline
from matching.extract import stable_json_hash
from matching.importing import KEY_FIELDS
from matching.models import MatchItem, MatchPair


class Command(BaseCommand):
    help = "Dựng lại khóa so khớp có chọn lọc"

    def add_arguments(self, parser):
        parser.add_argument("--units", action="store_true")
        parser.add_argument("--posts", action="store_true")
        parser.add_argument("--open-pairs", action="store_true")

    def handle(self, *args, units, posts, open_pairs, **opts):
        if units:
            batch, changed, seen = [], 0, 0
            qs = MatchItem.objects.filter(kind=MatchItem.Kind.RECORD).exclude(record__unit="").select_related("record")
            for it in qs.iterator(chunk_size=2000):
                seen += 1
                keys = pipeline.record_item_keys(it.record)
                version = stable_json_hash(keys)
                if version == it.version:
                    continue
                for k, v in keys.items():
                    setattr(it, k, v)
                it.version = version
                batch.append(it)
                if len(batch) >= 2000:
                    changed += self._save(batch)
                    batch = []
            changed += self._save(batch)
            self.stdout.write(f"Bản ghi có đơn vị: {seen:,}; đổi khóa: {changed:,}")
        if posts:
            n = 0
            for post in Post.objects.select_related("match_item").iterator():
                pipeline.upsert_item_for_post(post)
                n += 1
            self.stdout.write(f"Dựng lại {n} bài đăng")
        if open_pairs:
            open_qs = MatchPair.objects.filter(status__in=[MatchPair.Status.PENDING, MatchPair.Status.AUTO_LOW])
            ids = list(set(open_qs.values_list("item_a_id", flat=True)) | set(open_qs.values_list("item_b_id", flat=True)))
            n = 0
            for i in range(0, len(ids), 500):
                n += MatchItem.objects.filter(pk__in=ids[i:i + 500], active=True).update(dirty=True)
            self.stdout.write(f"Đánh dấu quét lại {n:,} mục trong {open_qs.count():,} cặp chưa duyệt")

    @staticmethod
    def _save(batch) -> int:
        if batch:
            with transaction.atomic():
                MatchItem.objects.bulk_update(batch, KEY_FIELDS + ["version"], batch_size=500)
        return len(batch)
