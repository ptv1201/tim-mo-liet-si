"""Chấm lại các cặp ĐÃ CÓ theo công thức mới, không quét lại cả kho 650.000 bản ghi.

    python manage.py rescore_pairs --refresh-keys   # dựng lại khóa (tên giữ dấu, tỉnh nơi hy sinh / nghĩa trang)
    python manage.py rescore_pairs                  # chỉ chấm lại cặp

- Cặp đang chờ / điểm thấp / đã từ chối: chấm lại; cặp từ chối chỉ mở lại khi điểm tăng ≥ 10 (như khi quét).
- Cặp MÁY tự gộp (luật M27) mà chấm lại không còn đủ điều kiện (VD tên khác dấu, luật M28): tách khỏi hồ sơ,
  trả về hàng chờ để người duyệt xem. Cặp người duyệt đã bấm duyệt / đã gửi thông báo thì giữ nguyên.
- Bản ghi đổi khóa KHÔNG bị đánh dấu "cần quét" (bài đăng tự tìm tới chúng ở lượt quét sau).
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from community.models import Post
from matching import pipeline
from matching.extract import stable_json_hash
from matching.importing import KEY_FIELDS
from matching.models import MatchItem, MatchPair
from matching.scoring import Profile, score
from matching.services import AUTO_MERGE_MIN, AUTO_MERGE_NOTE, auto_merge_reason, undo_auto_merge


class Command(BaseCommand):
    help = "Chấm lại các cặp đã có theo công thức mới"

    def add_arguments(self, parser):
        parser.add_argument("--refresh-keys", action="store_true")

    def handle(self, *args, refresh_keys, **opts):
        if refresh_keys:
            self.refresh_records()
            n = 0
            for post in Post.objects.select_related("match_item").iterator():
                pipeline.upsert_item_for_post(post)
                n += 1
            self.stdout.write(f"Dựng lại khóa {n} bài đăng")
        self.rescore()

    def refresh_records(self):
        ids = list(MatchItem.objects.filter(kind=MatchItem.Kind.RECORD).order_by("pk").values_list("pk", flat=True))
        changed = 0
        for i in range(0, len(ids), 2000):
            batch = []
            for it in MatchItem.objects.filter(pk__in=ids[i:i + 2000]).select_related("record"):
                keys = pipeline.record_item_keys(it.record)
                version = stable_json_hash(keys)
                if version == it.version:
                    continue
                for k, v in keys.items():
                    setattr(it, k, v)
                it.version = version
                batch.append(it)
            if batch:
                with transaction.atomic():
                    MatchItem.objects.bulk_update(batch, KEY_FIELDS + ["version"], batch_size=500)
                changed += len(batch)
            if (i // 2000) % 25 == 0:
                self.stdout.write(f"  khóa bản ghi: {i + 2000:,}/{len(ids):,}", ending="\n")
                self.stdout.flush()
        self.stdout.write(f"Dựng lại khóa bản ghi: đổi {changed:,}/{len(ids):,}")

    def rescore(self):
        dup_t = settings.MATCHING["DUPLICATE_THRESHOLD"]
        pend_t = settings.MATCHING["PENDING_THRESHOLD"]
        S = MatchPair.Status
        # Cặp đã chấm bằng công thức hiện hành thì bỏ qua (chạy lại sau khi bị ngắt giữa chừng không làm lại từ đầu)
        qs = MatchPair.objects.filter(status__in=[S.PENDING, S.AUTO_LOW, S.REJECTED]).exclude(
            scorer_version=settings.MATCHING["SCORER_VERSION"]) | MatchPair.objects.filter(
            status=S.APPROVED, review_note__startswith=AUTO_MERGE_NOTE).exclude(
            scorer_version=settings.MATCHING["SCORER_VERSION"])
        ids = list(qs.order_by("pk").values_list("pk", flat=True))
        stats = {"cap": len(ids), "unmerged": 0, "auto_merged": 0, "to_pending": 0, "to_low": 0, "score_100_left": 0}
        for i in range(0, len(ids), 300):
            for pair in MatchPair.objects.filter(pk__in=ids[i:i + 300]).select_related(
                    "item_a__record", "item_b__record", "item_a__post", "item_b__post"):
                a, b = pair.item_a, pair.item_b
                is_dup = a.kind == b.kind == MatchItem.Kind.RECORD
                s, bd = score(Profile.from_item(a), Profile.from_item(b), use_place=not is_dup)
                if is_dup:
                    s = pipeline.duplicate_adjust(a, b, s, bd)
                if pair.status == S.APPROVED:
                    pair.score, pair.score_breakdown = s, bd
                    pair.scorer_version = settings.MATCHING["SCORER_VERSION"]
                    # Chỉ tách cặp tự gộp vì TÊN KHÁC DẤU (luật M28). Cặp trùng y hệt mà điểm chấm riêng lẻ < 100 (lúc
                    # gộp được chấm bằng hồ sơ gộp, đủ thông tin hơn) thì giữ nguyên.
                    if "M28" in bd.get("rules", []) or not auto_merge_reason(pair):
                        if undo_auto_merge(pair, f"chấm lại theo luật mới còn {s:.0f} điểm"):
                            stats["unmerged"] += 1
                            pair.refresh_from_db()
                            pair.score, pair.score_breakdown = s, bd
                            pair.status = S.PENDING if s >= (dup_t if is_dup else pend_t) else S.AUTO_LOW
                            pair.save(update_fields=["score", "score_breakdown", "scorer_version", "status"])
                            continue
                    pair.save(update_fields=["score", "score_breakdown", "scorer_version"])
                    continue
                old = pair.status
                pair = pipeline.upsert_pair(a, b, s, bd, dup_t if is_dup else pend_t)
                if pipeline.try_auto_merge(pair):
                    stats["auto_merged"] += 1
                elif pair.status != old:
                    stats["to_pending" if pair.status == S.PENDING else "to_low"] += 1
            self.stdout.write(f"  cặp: {min(i + 300, len(ids)):,}/{len(ids):,}")
        stats["score_100_left"] = MatchPair.objects.filter(status=S.PENDING, score__gte=AUTO_MERGE_MIN).count()
        self.stdout.write(f"Chấm lại xong: {stats}")
