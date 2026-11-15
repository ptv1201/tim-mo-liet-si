"""Nhập hồ sơ liệt sĩ theo đơn vị thu thập từ nguoiduado.vn (xem crawler/crawl_nguoiduado.py).

    python manage.py import_nguoiduado ../crawl_data/nguoiduado_all.csv
    python manage.py import_nguoiduado ../crawl_data/nguoiduado_all.csv --dry-run

Đặc điểm dữ liệu (đã đối chiếu 7.183 dòng):
- Ô trống được ghi là "--".
- Một số ngày là SỐ NGÀY kiểu Excel (VD "26396" = 07/04/1972) do trang web nhập từ file Excel.
- "DonVi" là đơn vị chiến đấu thật (VD "C244 F312", "c2, d1, e141, f7, qđ4") -> dùng để so khớp đơn vị.
- "CapBacChucVu" dạng "H1 - CS" (cấp bậc - chức vụ) hoặc chỉ chức vụ ("Tiểu Đội Phó").
- "NguoiThan" dạng "Tên cha: … Tên mẹ: …" -> tách thành tên cha, tên mẹ (dùng để so khớp).
- "TenNghiaTrang" chỉ là trạng thái ("Đang tìm kiếm", "Chưa xác định"), không phải tên nghĩa trang.
- Nguồn là website tình nguyện tổng hợp danh sách từ các đơn vị, nên đánh dấu là nguồn CỘNG ĐỒNG,
  không phải cơ quan nhà nước.
Chạy lại được: bản ghi đã có (theo ID nguồn) được cập nhật, không nhân đôi.
"""
import csv
import re
from datetime import date, datetime, timedelta, timezone as dt_tz
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from matching.models import MartyrRecord
from matching.normalize import norm

from .import_lietsi_ccb import clean, clean_name, year_of

SOURCE = "nguoiduado.vn – Hồ sơ liệt sĩ theo đơn vị"
PROVIDER = "Website Người đưa đò (nguoiduado.vn)"
PLACEHOLDERS = {"--", "-", "---", "đang tìm kiếm", "chưa xác định", "không rõ", "chưa rõ"}
_EXCEL_EPOCH = date(1899, 12, 30)


def value(v: str, limit: int = 500) -> str:
    v = clean(v, limit)
    return "" if v.lower() in PLACEHOLDERS else v


def excel_or_text_date(v: str) -> str:
    """'26396' (số ngày Excel) -> '07/04/1972'; còn lại giữ nguyên."""
    v = value(v, 40)
    if re.fullmatch(r"\d{5}", v) and 10000 < int(v) < 50000:
        return (_EXCEL_EPOCH + timedelta(days=int(v))).strftime("%d/%m/%Y")
    return v


def rank_and_position(v: str) -> tuple[str, str]:
    """'H1 - CS' -> ('H1', 'CS'); 'Tiểu Đội Phó' -> ('', 'Tiểu Đội Phó')."""
    v = value(v, 200)
    if " - " in v:
        rank, pos = v.split(" - ", 1)
        return rank.strip()[:80], pos.strip()[:120]
    return "", v[:120]


# "Tên cha: A Tên mẹ: B", "Tên mẹ B Tên vợ: C", "Mẹ: B"; dừng ở nhãn người thân kế tiếp
_KIN = r"(?:cha|bố|mẹ|vợ|chồng|anh|chị|em|con|ông|bà)"
_PARENT = re.compile(
    r"(?:tên\s*(cha|bố|mẹ)\s*:?|\b(cha|bố|mẹ)\s*:)\s*(.*?)(?=\s*(?:tên\s*" + _KIN + r"\s*:?|\b" + _KIN + r"\s*:)|$)",
    re.I,
)


def parents(v: str) -> tuple[str, str]:
    father = mother = ""
    for who1, who2, name in _PARENT.findall(value(v, 300)):
        who, name = who1 or who2, clean(name, 120)
        if who.lower() in ("cha", "bố"):
            father = father or name
        else:
            mother = mother or name
    return father, mother


def to_record(row: dict, collected_at) -> MartyrRecord:
    rank, position = rank_and_position(row.get("CapBacChucVu"))
    father, mother = parents(row.get("NguoiThan"))
    death_date = excel_or_text_date(row.get("NgayHySinh"))
    status = value(row.get("TenNghiaTrang"))
    org = ", ".join(x for x in (value(row.get("TenDonViGhiDanh")), value(row.get("QuanKhuQuanDoan"))) if x)
    rec = MartyrRecord(
        full_name=clean_name(value(row.get("HoTenLietSi"), 200)),
        birth_year=year_of(value(row.get("NamSinh"), 40)),
        hometown=value(row.get("QueQuan"), 300),
        unit=value(row.get("DonVi"), 200),
        rank=rank, position=position,
        enlist_date=excel_or_text_date(row.get("NgayNhapNgu")),
        death_date=death_date,
        death_year=year_of(death_date),
        death_place=value(row.get("NoiHySinh"), 500),   # "Trường hợp HS/Nơi HS/Nơi mai táng"
        cemetery=status if status and "nghĩa trang" in status.lower() else "",
        father_name=father, mother_name=mother,
        relatives=value(row.get("NguoiThan"), 300),
        source=SOURCE,
        source_ref=str(row.get("ID") or "").strip(),
        source_url=(row.get("URL") or "").strip()[:500],
        source_kind=MartyrRecord.SourceKind.COMMUNITY,
        reporting_org=org[:200],
        provider_name=PROVIDER,
        provider_role="volunteer",
        raw={k: v for k, v in row.items() if k != "Trang"},
        collected_at=collected_at,
    )
    text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
    years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
    rec.search_text = " " + norm(f"{text} {years}") + " "  # bulk_create không gọi save()
    return rec


UPDATE_FIELDS = ["full_name", "birth_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
                 "death_year", "death_place", "cemetery", "father_name", "mother_name", "relatives", "source_url", "source_kind",
                 "reporting_org", "provider_name", "provider_role", "raw", "collected_at", "search_text"]


class Command(BaseCommand):
    help = "Nhập hồ sơ liệt sĩ theo đơn vị từ nguoiduado.vn (CSV do crawler tạo)"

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
        records, skipped = {}, 0
        for row in rows:
            rec = to_record(row, collected_at)
            if not rec.full_name or not rec.source_ref:
                skipped += 1
                continue
            records[rec.source_ref] = rec
        vals = list(records.values())
        self.stdout.write(f"Đọc {len(rows)} dòng, hợp lệ {len(records)}, bỏ qua {skipped} (thiếu tên hoặc ID).")
        self.stdout.write(
            f"Có năm sinh: {sum(1 for r in vals if r.birth_year)}; năm hy sinh: {sum(1 for r in vals if r.death_year)}; "
            f"đơn vị: {sum(1 for r in vals if r.unit)}; tên cha/mẹ: {sum(1 for r in vals if r.father_name or r.mother_name)}."
        )
        if dry_run:
            return
        existing = dict(MartyrRecord.objects.filter(source=SOURCE).values_list("source_ref", "pk"))
        new, upd = [], []
        for ref, r in records.items():
            if ref in existing:
                r.pk = existing[ref]
                upd.append(r)
            else:
                new.append(r)
        with transaction.atomic():
            MartyrRecord.objects.bulk_create(new, batch_size=batch)
            if upd:
                MartyrRecord.objects.bulk_update(upd, UPDATE_FIELDS, batch_size=batch)
        self.stdout.write(self.style.SUCCESS(
            f"Đã nhập {len(new)} bản ghi mới, cập nhật {len(upd)}. "
            "Chạy `python manage.py run_matching --full` để chuẩn hóa và so khớp."
        ))
