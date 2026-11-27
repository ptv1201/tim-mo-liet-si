"""Loại mộ không rõ tên ("Lạc danh", "Khuyết danh", "Chưa rõ tên"…) khỏi so khớp (luật M05).

    python manage.py fix_nameless_records            # xem trước
    python manage.py fix_nameless_records --apply

Bản ghi vẫn nằm trong kho và vẫn tìm được bằng ô tìm kiếm; chỉ có khóa so khớp bị tắt.
Các cặp chưa được người duyệt quyết định (chờ duyệt / điểm thấp) dính tới các mộ này bị xóa;
cặp đã duyệt được giữ nguyên.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count, Q

from matching import pipeline
from matching.extract import stable_json_hash
from matching.importing import KEY_FIELDS
from matching.models import MatchItem, MatchPair
from matching.normalize import is_nameless

# Lọc thô bằng SQL rồi kiểm tra chính xác bằng is_nameless
ROUGH = r"danh|tuong niem|chua|khong"


class Command(BaseCommand):
    help = "Tắt so khớp cho mộ không rõ tên"

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, apply, **opts):
        items = []
        for it in (MatchItem.objects.filter(kind=MatchItem.Kind.RECORD, active=True, norm_name__iregex=ROUGH)
                   .select_related("record").iterator()):
            if is_nameless(it.record.full_name):
                items.append(it)
        ids = [it.pk for it in items]
        open_status = [MatchPair.Status.PENDING, MatchPair.Status.AUTO_LOW]
        n_pairs = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            for row in (MatchPair.objects.filter(Q(item_a_id__in=chunk) | Q(item_b_id__in=chunk))
                        .values("status").annotate(c=Count("id"))):
                n_pairs[row["status"]] = n_pairs.get(row["status"], 0) + row["c"]
        self.stdout.write(f"Mộ không rõ tên đang tham gia so khớp: {len(items):,}")
        self.stdout.write(f"Cặp liên quan theo trạng thái: {n_pairs}")
        if not apply:
            self.stdout.write(self.style.WARNING("Chỉ xem trước. Thêm --apply để sửa."))
            return
        deleted = 0
        with transaction.atomic():
            for it in items:
                keys = pipeline.record_item_keys(it.record)
                for k, v in keys.items():
                    setattr(it, k, v)
                it.version, it.active, it.dirty = stable_json_hash(keys), False, False
            MatchItem.objects.bulk_update(items, KEY_FIELDS + ["version", "active", "dirty"], batch_size=500)
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                deleted += MatchPair.objects.filter(Q(item_a_id__in=chunk) | Q(item_b_id__in=chunk),
                                                    status__in=open_status).delete()[0]
        self.stdout.write(self.style.SUCCESS(f"Đã tắt so khớp {len(items):,} mộ, xóa {deleted:,} cặp chưa duyệt."))
