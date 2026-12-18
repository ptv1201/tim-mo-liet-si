"""Nhập danh sách mộ liệt sĩ THEO NGHĨA TRANG thu thập từ nguoiduado.vn (crawler/crawl_nguoiduado_nghiatrang.py).

    python manage.py import_nguoiduado_nghiatrang ../crawl_data/nguoiduado_nghiatrang.csv --dry-run
    python manage.py import_nguoiduado_nghiatrang ../crawl_data/nguoiduado_nghiatrang.csv

Đặc điểm dữ liệu:
- Mỗi dòng là một mộ trong một nghĩa trang cụ thể, có VỊ TRÍ MỘ ("Lô mộ: 3 Hàng mộ: 48 Số mộ: 19") -> bổ sung
  đúng phần mà nguồn "hồ sơ theo đơn vị" của cùng trang thiếu (nơi an táng).
- Ô không rõ ghi "?", "Chưa rõ", '""'; nguyên quán dạng ", , Quảng bình" (xã, huyện, tỉnh có thể trống).
- Ngày hy sinh có thể thiếu ngày ("--/08/1958").
- Nguồn là website tình nguyện -> nguồn CỘNG ĐỒNG, chưa xác minh.
Nhập tăng dần theo mã băm từng dòng: chạy lại không nhân đôi.
"""
import csv
import re
from datetime import datetime, timezone as dt_tz
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from matching.importing import RecordSync, row_hash
from matching.models import MartyrRecord
from matching.normalize import norm

from .import_lietsi_ccb import clean, clean_name, year_of

SOURCE = "nguoiduado.vn – Danh sách mộ theo nghĩa trang"
PROVIDER = "Website Người đưa đò (nguoiduado.vn)"
PLACEHOLDERS = {"?", "--", "-", '""', "chưa rõ", "không rõ", "chưa xác định", "null"}


def value(v, limit: int = 500) -> str:
    v = clean(v or "", limit).strip().strip('"').strip()
    return "" if v.lower() in PLACEHOLDERS else v


def hometown(v: str) -> str:
    """', , Quảng bình' -> 'Quảng bình'; 'Hải Anh, Hải Hậu, Nam Định' giữ nguyên."""
    parts = [p.strip() for p in value(v, 300).split(",")]
    return ", ".join(p for p in parts if p and p.lower() not in PLACEHOLDERS)


def death_date(v: str) -> str:
    v = value(v, 40)
    return re.sub(r"^(--/)+", "", v)  # '--/08/1958' -> '08/1958'


def to_record(row: dict, collected_at) -> MartyrRecord:
    cemetery = ", ".join(x for x in (value(row.get("TenNghiaTrang"), 300), value(row.get("TinhThanh"), 80)) if x)
    dd = death_date(row.get("NgayHySinh"))
    rank_pos = value(row.get("CapBacChucVu"), 200)
    rank, position = (rank_pos.split(" - ", 1) + [""])[:2] if " - " in rank_pos else ("", rank_pos)
    rec = MartyrRecord(
        full_name=clean_name(value(row.get("HoTenLietSi"), 200)),
        birth_year=year_of(value(row.get("NamSinh"), 40)),
        hometown=hometown(row.get("QueQuan")),
        unit=value(row.get("DonVi"), 200),
        rank=rank.strip()[:80], position=position.strip()[:120],
        death_date=dd,
        death_year=year_of(dd),
        cemetery=cemetery[:500],
        grave_location=re.sub(r"\s+", " ", value(row.get("ViTriMo"), 200)).strip()[:120],
        source=SOURCE,
        source_ref=str(row.get("ID") or "").strip(),
        source_url=(row.get("URL") or "").strip()[:500],
        source_kind=MartyrRecord.SourceKind.COMMUNITY,
        provider_name=PROVIDER,
        provider_role="volunteer",
        raw={k: v for k, v in row.items() if k != "Trang"},
        collected_at=collected_at,
    )
    text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
    years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
    rec.search_text = " " + norm(f"{text} {years}") + " "  # bulk_create không gọi save()
    return rec


UPDATE_FIELDS = ["full_name", "birth_year", "hometown", "unit", "rank", "position", "death_date", "death_year",
                 "cemetery", "grave_location", "source_url", "source_kind", "provider_name", "provider_role",
                 "raw", "collected_at", "search_text"]


class Command(BaseCommand):
    help = "Nhập danh sách mộ theo nghĩa trang từ nguoiduado.vn (CSV do crawler tạo)"

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--batch", type=int, default=500)

    def handle(self, csv_path, dry_run, batch, **_):
        path = Path(csv_path)
        if not path.exists():
            raise CommandError(f"Không thấy file {path}")
        collected_at = datetime.fromtimestamp(path.stat().st_mtime, tz=dt_tz.utc)
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        records, hashes, skipped = {}, {}, 0
        for row in rows:
            rec = to_record(row, collected_at)
            if not rec.full_name or not rec.source_ref:
                skipped += 1
                continue
            records[rec.source_ref] = rec
            hashes[rec.source_ref] = row_hash(row)
        vals = list(records.values())
        n = len(vals) or 1
        self.stdout.write(f"Đọc {len(rows)} dòng, hợp lệ {len(records)}, bỏ qua {skipped} (thiếu tên hoặc ID); "
                          f"{len({r.cemetery for r in vals})} nghĩa trang.")
        for label, cnt in (("năm sinh", sum(1 for r in vals if r.birth_year)),
                           ("năm hy sinh", sum(1 for r in vals if r.death_year)),
                           ("quê quán", sum(1 for r in vals if r.hometown)),
                           ("đơn vị", sum(1 for r in vals if r.unit)),
                           ("vị trí mộ", sum(1 for r in vals if r.grave_location))):
            self.stdout.write(f"  có {label}: {cnt} ({100 * cnt / n:.1f}%)")
        if dry_run:
            return
        sync = RecordSync(SOURCE, UPDATE_FIELDS, batch=batch, match_now=True, log=self.stdout.write)
        for ref, rec in records.items():
            sync.add(rec, hashes[ref])
        st = sync.finish()
        self.stdout.write(self.style.SUCCESS(f"Xong: {st.summary()} Bấm Quét so khớp để so các dòng mới/đổi."))
