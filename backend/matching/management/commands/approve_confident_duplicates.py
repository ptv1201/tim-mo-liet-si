"""Luật D16: duyệt hàng loạt cặp nghi trùng 99–100 điểm giữa hai bản ghi nguồn cộng đồng, gộp thành bản ghi tổng hợp.

    python manage.py approve_confident_duplicates --dry-run      # chỉ đếm
    python manage.py approve_confident_duplicates                # duyệt và gộp
    python manage.py approve_confident_duplicates --refresh-all  # dựng lại bản ghi tổng hợp của mọi hồ sơ đã gộp

Không đụng cặp có bài đăng (gia đình tìm mộ), cặp có nguồn nhà nước, cặp dưới ngưỡng.
"""
import time

from django.core.management.base import BaseCommand
from django.db import OperationalError

from matching.models import Case, MartyrRecord, MatchItem, MatchPair
from matching.services import (AUTO_NOTES, ModerationError, approve, auto_close_conflict, merge_conflicts,
                               refresh_primary)

NOTE = "Duyệt tự động theo luật D16 (≥ 99 điểm, hai danh sách cộng đồng)"


def _retry(fn, tries=5):
    for i in range(tries):
        try:
            return fn()
        except OperationalError:  # SQLite đang bị tiến trình khác ghi: chờ rồi thử lại
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


class Command(BaseCommand):
    help = "Duyệt cặp nghi trùng ≥ 99 điểm giữa hai bản ghi nguồn cộng đồng (luật D16)"

    def add_arguments(self, parser):
        parser.add_argument("--min-score", type=float, default=98.5, help="Điểm tối thiểu (98,5 hiện là 99)")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--refresh-all", action="store_true",
                            help="Dựng lại bản ghi đại diện + thông tin tổng hợp cho mọi hồ sơ có bản ghi")
        parser.add_argument("--recheck", action="store_true",
                            help="Luật D17: tách lại mọi cặp bản ghi do MÁY gộp mà có trường hai bên ghi khác nhau")

    def recheck(self, dry_run, t0):
        """Luật D17 cho dữ liệu đã gộp: (1) mỗi hồ sơ có từ 2 bản ghi: bản ghi do MÁY gộp mà ghi khác với bản ghi đã
        có trong hồ sơ thì bị tách (kể cả gộp bắc cầu A~B, B~C); (2) cặp máy đã duyệt mà hai bản ghi ghi khác nhau
        nhưng không còn chung hồ sơ: đưa về hàng chờ cho người xem."""
        from django.db.models import Count, Q
        from matching.conflicts import conflicting_fields
        from matching.services import split_conflicting_members
        case_ids = list(Case.objects.annotate(n=Count("items", filter=Q(items__kind=MatchItem.Kind.RECORD)))
                        .filter(n__gte=2).values_list("pk", flat=True))
        self.stdout.write(f"Kiểm tra {len(case_ids):,} hồ sơ có từ 2 bản ghi…")
        split_items = touched = 0
        for n, cid in enumerate(case_ids, 1):
            if n % 10000 == 0:
                self.stdout.write(f"  {n:,}/{len(case_ids):,}: tách {split_items:,} bản ghi khỏi {touched:,} hồ sơ "
                                  f"({time.time() - t0:.0f}s)")
            case = Case.objects.filter(pk=cid).first()
            if case is None:
                continue
            if dry_run:
                from matching.models import CaseMember
                recs = [m.item.record for m in CaseMember.objects.filter(case=case, item__kind=MatchItem.Kind.RECORD)
                        .select_related("item__record").order_by("pk")]
                bad = sum(1 for i, r in enumerate(recs[1:], 1) if any(conflicting_fields(r, k) for k in recs[:i]))
            else:
                bad = len(_retry(lambda: split_conflicting_members(case)))
            if bad:
                split_items += bad
                touched += 1
        self.stdout.write(f"  Hồ sơ: {'sẽ ' if dry_run else 'đã '}tách {split_items:,} bản ghi khỏi {touched:,} hồ sơ")
        # (2) cặp máy đã duyệt nhưng hai bản ghi ghi khác nhau -> về hàng chờ
        auto = Q()
        for note in AUTO_NOTES:
            auto |= Q(review_note__startswith=note)
        ids = list(MatchPair.objects.filter(auto, status=MatchPair.Status.APPROVED, item_a__kind=MatchItem.Kind.RECORD,
                                            item_b__kind=MatchItem.Kind.RECORD).values_list("pk", flat=True))
        by_pk = MatchPair.objects.select_related("item_a__record", "item_b__record")
        back = 0
        for pk in ids:
            p = by_pk.filter(pk=pk).first()
            fields = conflicting_fields(p.item_a.record, p.item_b.record)
            if not fields:
                continue
            back += 1
            if dry_run or (p.item_a.case_id and p.item_a.case_id == p.item_b.case_id):
                continue  # vẫn chung hồ sơ: do người duyệt nối (luôn được giữ), để nguyên
            p.status = MatchPair.Status.PENDING
            p.reviewed_by = p.reviewed_at = p.verified_at = p.verified_by = None
            p.verify_note = ""
            p.review_note = (p.review_note + f"\n[Tách lại: luật D17, hai nguồn ghi khác nhau ở {', '.join(fields)}]").strip()
            _retry(lambda: p.save())
        self.stdout.write(f"  Cặp máy đã gộp mà hai nguồn ghi khác nhau: {back:,} cặp {'sẽ ' if dry_run else 'đã '}"
                          f"về hàng chờ duyệt")
        shown = MartyrRecord.objects.filter(merged_into__isnull=True).count()
        self.stdout.write(f"Xong sau {time.time() - t0:.0f}s. Tìm kiếm hiện {shown:,} bản ghi.")
    def handle(self, *args, **o):
        t0 = time.time()
        if o["recheck"]:
            return self.recheck(o["dry_run"], t0)
        if not o["refresh_all"]:
            K = MartyrRecord.SourceKind.COMMUNITY
            qs = (MatchPair.objects.filter(status=MatchPair.Status.PENDING, score__gte=o["min_score"],
                                           item_a__kind=MatchItem.Kind.RECORD, item_b__kind=MatchItem.Kind.RECORD,
                                           item_a__record__source_kind=K, item_b__record__source_kind=K)
                  .order_by("-score", "pk"))
            ids = list(qs.values_list("pk", flat=True))
            self.stdout.write(f"{len(ids):,} cặp đạt điều kiện")
            if o["dry_run"]:
                return
            done = skipped = conflict = 0
            for n, pk in enumerate(ids, 1):
                pair = MatchPair.objects.select_related("item_a__case", "item_b__case").get(pk=pk)
                if pair.status != MatchPair.Status.PENDING:
                    skipped += 1
                    continue
                if merge_conflicts(pair):  # luật D17: xung đột nội dung -> đóng cặp, không gộp
                    _retry(lambda: auto_close_conflict(pair))
                    conflict += 1
                    continue
                try:
                    # rescan_only=set(): không bắt hồ sơ quét lại (cặp trùng giữa hai danh sách, không phải bài đăng)
                    _retry(lambda: approve(pair, None, NOTE, merge=True, rescan_only=set()))
                    done += 1
                except ModerationError:
                    skipped += 1
                if n % 500 == 0:
                    self.stdout.write(f"  {n:,}/{len(ids):,} ({time.time() - t0:.0f}s)")
            self.stdout.write(f"Đã duyệt và gộp {done:,} cặp, bỏ qua {skipped:,}, đã đóng (không gộp) vì hai nguồn "
                              f"xung đột nội dung (D17) {conflict:,}.")
        # Dựng lại bản ghi tổng hợp: mọi hồ sơ có từ 2 bản ghi (sau khi thêm tính năng tổng hợp, luật D15)
        if o["refresh_all"] and not o["dry_run"]:
            case_ids = list(Case.objects.filter(items__kind=MatchItem.Kind.RECORD).values_list("pk", flat=True)
                            .distinct())
            self.stdout.write(f"Dựng lại bản ghi tổng hợp cho {len(case_ids):,} hồ sơ…")
            for n, cid in enumerate(case_ids, 1):
                _retry(lambda: refresh_primary(Case.objects.get(pk=cid)))
                if n % 5000 == 0:
                    self.stdout.write(f"  {n:,}/{len(case_ids):,} ({time.time() - t0:.0f}s)")
        n_comb = MartyrRecord.objects.filter(combined__isnull=False).count()
        shown = MartyrRecord.objects.filter(merged_into__isnull=True).count()
        self.stdout.write(f"Xong sau {time.time() - t0:.0f}s. Tìm kiếm hiện {shown:,} bản ghi; "
                          f"{n_comb:,} bản ghi đại diện có thông tin tổng hợp từ nguồn khác.")
