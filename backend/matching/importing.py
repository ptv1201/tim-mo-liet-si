"""Đồng bộ bản ghi từ một nguồn theo kiểu TĂNG DẦN, dùng chung cho mọi lệnh nhập.

Mỗi dòng của file nguồn có một mã băm nội dung (row_hash). Khi nạp lại file:
- dòng có mã nguồn (source_ref) MỚI            -> thêm
- dòng đã có nhưng nội dung KHÁC lần trước     -> cập nhật đúng dòng đó + dựng lại khóa so khớp
- dòng GIỐNG HỆT lần trước                     -> bỏ qua (không ghi gì vào CSDL)
- dòng có trong CSDL nhưng không còn trong file -> giữ nguyên, chỉ báo số lượng (không tự xóa dữ liệu)

Nhờ vậy nạp lại một file 600.000 dòng chỉ thêm vài dòng thì chỉ vài dòng đó được ghi và so khớp lại.

Trùng GIỮA CÁC NGUỒN (luật D15): sau khi ghi, mỗi dòng mới/đổi được đối chiếu ngay với bản ghi đã có ở mọi nguồn
(cùng họ tên + năm hy sinh + năm sinh không lệch). Trùng chắc chắn thì gộp vào chung hồ sơ liệt sĩ; dòng nguồn vẫn giữ
(biết nguồn nào ghi nhận gì) nhưng tìm kiếm chỉ hiện một bản ghi đại diện. Nhờ vậy nạp nhiều nguồn lớn chép lại của
nhau không làm tìm kiếm hiện một người nhiều lần, và không đẻ hàng chục nghìn cặp chờ duyệt.
"""
import hashlib
import json
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from . import pipeline
from .extract import stable_json_hash
from .models import MartyrRecord, MatchItem


# Các cột khóa so khớp của MatchItem (đúng thứ tự pipeline._keys trả về)
KEY_FIELDS = ["accent_name", "death_area", "cemetery_area", "norm_name", "given_name", "aliases", "birth_year", "death_year", "province_keys", "district",
              "commune", "units", "parents", "cemetery", "old_provinces"]


def row_hash(row: dict, ignore=("STT", "Trang", "Gốc")) -> str:
    """Mã băm nội dung một dòng (bỏ các cột chỉ là số thứ tự/trang, vốn đổi khi file được sắp lại)."""
    clean = {k: ("" if v is None else str(v).strip()) for k, v in row.items() if k not in ignore}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass
class SyncStats:
    read: int = 0
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    skipped: int = 0
    missing: int = 0
    merged: int = 0
    dup_pending: int = 0
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        return (f"đọc {self.read:,} dòng: thêm {self.new:,}, cập nhật {self.changed:,}, giữ nguyên {self.unchanged:,}, "
                f"bỏ qua {self.skipped:,} (thiếu tên/mã); {self.missing:,} bản ghi cũ không còn trong file (vẫn giữ). "
                f"Trùng với bản ghi đã có: gộp ngay {self.merged:,}, chờ duyệt {self.dup_pending:,}.")


class RecordSync:
    """Dùng: s = RecordSync(source, update_fields); s.add(rec, hash) cho từng dòng; s.finish()."""

    def __init__(self, source: str, update_fields: list[str], batch: int = 2000, match_now: bool = True,
                 log=print, dedupe: bool = True):
        self.dedupe = dedupe
        self.touched: list[int] = []  # MatchItem mới/đổi khóa: đối chiếu trùng khi finish()
        self.source = source
        self.update_fields = list(dict.fromkeys(update_fields + ["row_hash", "search_text", "updated_at"]))
        self.batch = batch
        # match_now=True: bản ghi mới/đổi sẽ được quét so khớp ở lượt quét kế tiếp (nguồn nhỏ).
        # False: chỉ dựng khóa; bài đăng tự tìm tới khi được quét (nguồn rất lớn, VD 600.000 mộ).
        self.match_now = match_now
        self.log = log
        self.stats = SyncStats()
        self.existing = {ref: (pk, h) for ref, pk, h in
                         MartyrRecord.objects.filter(source=source).values_list("source_ref", "pk", "row_hash")}
        self.seen: set[str] = set()
        self._new: list[MartyrRecord] = []
        self._upd: list[MartyrRecord] = []

    def add(self, rec: MartyrRecord, h: str):
        self.stats.read += 1
        ref = rec.source_ref
        if not ref or not rec.full_name or ref in self.seen:
            self.stats.skipped += 1
            return
        self.seen.add(ref)
        rec.source = self.source
        rec.row_hash = h
        if not rec.search_text:  # bulk_create không gọi save(): lệnh nạp quên dựng thì dựng ở đây
            from .normalize import norm
            text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
            years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
            rec.search_text = " " + norm(f"{text} {years}") + " "
        old = self.existing.get(ref)
        if old is None:
            self._new.append(rec)
        elif old[1] != h:
            rec.pk = old[0]
            rec.updated_at = timezone.now()
            self._upd.append(rec)
        else:
            self.stats.unchanged += 1
        if len(self._new) + len(self._upd) >= self.batch:
            self._flush()

    def _items_for(self, recs: list[MartyrRecord]) -> list[MatchItem]:
        items = []
        for r in recs:
            keys = pipeline.record_item_keys(r)
            items.append(MatchItem(record=r, kind=MatchItem.Kind.RECORD, version=stable_json_hash(keys),
                                   dirty=self.match_now, active=bool(keys["norm_name"]), **keys))
        return items

    def _flush(self):
        if not (self._new or self._upd):
            return
        with transaction.atomic():
            if self._new:
                created = MartyrRecord.objects.bulk_create(self._new, batch_size=1000)
                new_items = MatchItem.objects.bulk_create(self._items_for(created), batch_size=1000)
                self.touched += [i.pk for i in new_items if i.pk]
                self.stats.new += len(created)
            if self._upd:
                MartyrRecord.objects.bulk_update(self._upd, self.update_fields, batch_size=500)
                # Dựng lại khóa so khớp của đúng các dòng đã đổi; khóa đổi thì đánh dấu cần quét lại
                by_rec = {i.record_id: i for i in MatchItem.objects.filter(record_id__in=[r.pk for r in self._upd])}
                changed_items, missing = [], []
                for r in self._upd:
                    keys = pipeline.record_item_keys(r)
                    item = by_rec.get(r.pk)
                    if item is None:
                        missing.append(r)
                        continue
                    version = stable_json_hash(keys)
                    if item.version != version:
                        for k, v in keys.items():
                            setattr(item, k, v)
                        item.version, item.dirty, item.active = version, True, bool(keys["norm_name"])
                        changed_items.append(item)
                if changed_items:
                    MatchItem.objects.bulk_update(changed_items, KEY_FIELDS + ["version", "dirty", "active"],
                                                  batch_size=500)
                    self.touched += [i.pk for i in changed_items]
                if missing:
                    made = MatchItem.objects.bulk_create(self._items_for(missing), batch_size=500)
                    self.touched += [i.pk for i in made if i.pk]
                self.stats.changed += len(self._upd)
        self._new, self._upd = [], []
        self.log(f"  … thêm {self.stats.new:,}, cập nhật {self.stats.changed:,}, giữ nguyên {self.stats.unchanged:,}")

    def finish(self) -> SyncStats:
        self._flush()
        self.stats.missing = len(set(self.existing) - self.seen)
        if self.dedupe and self.touched:
            self.log(f"  đối chiếu trùng với bản ghi đã có cho {len(self.touched):,} dòng mới/đổi…")
            d = pipeline.dedupe_on_import(self.touched, progress=lambda n: self.log(f"    … {n:,} dòng"))
            self.stats.merged, self.stats.dup_pending = d["merged"], d["pending"]
        # Đã tự dựng khóa so khớp cho từng dòng: lượt quét sau không phải dựng lại cả nguồn
        pipeline._set_watermark("records", timezone.now())
        return self.stats
