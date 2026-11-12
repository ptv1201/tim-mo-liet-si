"""Nhập dữ liệu liệt sĩ do cựu chiến binh cung cấp, thu thập từ chinhsachquandoi.gov.vn.

    python manage.py import_lietsi_ccb ../crawl_data/lietsi_data.csv
    python manage.py import_lietsi_ccb ../crawl_data/lietsi_data.csv --dry-run   # chỉ thống kê

Cột CSV: STT, ID, URL, HoTenLietSi, QueQuan, NgayNhapNgu, CapBac, ChucVu, DonVi, NgayHiSinh, LyDoHiSinh,
DiaDiemHiSinh, NoiAnTang, NguoiCungCap_HoTen, NguoiCungCap_NamSinh, NguoiCungCap_DienThoai,
NguoiCungCap_DiaChi, NguoiCungCap_NamNhapNgu, NguoiCungCap_CapBac, NguoiCungCap_ChucVu, NguoiCungCap_DonVi

Lưu ý về ý nghĩa cột (đã đối chiếu dữ liệu):
- "DonVi" trùng với "NguoiCungCap_DonVi" (Bộ CHQS tỉnh…): là đơn vị TIẾP NHẬN thông tin, không phải
  đơn vị chiến đấu của liệt sĩ -> lưu vào reporting_org, không dùng để so khớp đơn vị.
- "NgayNhapNgu" dạng YYYYMMDD, có thể thiếu tháng/ngày (00).
- Điện thoại, địa chỉ người cung cấp là dữ liệu cá nhân: chỉ kiểm duyệt viên xem được.
Lệnh chạy lại được nhiều lần: bản ghi đã có (theo ID nguồn) được cập nhật, không nhân đôi.
"""
import csv
import re
from datetime import datetime, timezone as dt_tz
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from matching.models import MartyrRecord
from matching.normalize import norm

SOURCE = "chinhsachquandoi.gov.vn – Cựu chiến binh cung cấp thông tin liệt sĩ"
_YEAR = re.compile(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b")
EMPTY = {"", "không rõ", "khong ro", "không", "chưa rõ", "-", "?", "k rõ"}


_LEADING_JUNK = re.compile(r"^[\s'\"`,.;:\-_*+=~!?/\|()\[\]]+")
_NAME_PREFIX = re.compile(r"^(liệt\s*s[ĩỹiy]|ls|đ\s*/\s*c|đồng\s*chí)(?![a-zà-ỹ])\s*[:.\-]?\s*", re.I)


def clean(v: str, limit: int = 500) -> str:
    """Gộp khoảng trắng, bỏ ký tự rác ở đầu/cuối (dấu nháy, dấu phẩy… do nhập liệu)."""
    v = re.sub(r"\s+", " ", (v or "").strip())
    v = _LEADING_JUNK.sub("", v).strip(" .,;:'\"")
    return "" if v.lower() in EMPTY else v[:limit]


def clean_name(v: str) -> str:
    """"' Liệt sĩ: Phạm Văn Lý" -> "Phạm Văn Lý"; ",,,,Sơn" -> "Sơn". Bản gốc vẫn giữ trong raw."""
    v = clean(v, 200)
    prev = None
    while prev != v:
        prev = v
        v = clean(_NAME_PREFIX.sub("", v), 200)
    return v[:120]


def year_of(v: str):
    m = _YEAR.search(v or "")
    return int(m.group(1)) if m else None


def enlist_date(v: str) -> str:
    """19670830 -> 30/08/1967; 19670800 -> 08/1967; 19670000 -> 1967; khác -> giữ nguyên."""
    v = (v or "").strip()
    if re.fullmatch(r"\d{8}", v):
        y, m, d = v[:4], v[4:6], v[6:]
        if m == "00":
            return y
        if d == "00":
            return f"{m}/{y}"
        return f"{d}/{m}/{y}"
    return clean(v, 40)


def to_record(row: dict, collected_at) -> MartyrRecord:
    detail = ", ".join(x for x in (clean(row.get("NguoiCungCap_CapBac")), clean(row.get("NguoiCungCap_ChucVu")),
                                   clean(row.get("NguoiCungCap_DonVi"))) if x)
    rec = MartyrRecord(
        full_name=clean_name(row.get("HoTenLietSi")),
        hometown=clean(row.get("QueQuan"), 300),
        rank=clean(row.get("CapBac"), 80),
        position=clean(row.get("ChucVu"), 120),
        enlist_date=enlist_date(row.get("NgayNhapNgu")),
        death_year=year_of(row.get("NgayHiSinh")),
        death_date=clean(row.get("NgayHiSinh"), 40),
        death_reason=clean(row.get("LyDoHiSinh"), 300),
        death_place=clean(row.get("DiaDiemHiSinh"), 500),
        cemetery=clean(row.get("NoiAnTang"), 500),
        source=SOURCE,
        source_ref=str(row.get("ID") or "").strip(),
        source_url=(row.get("URL") or "").strip()[:500],
        source_kind=MartyrRecord.SourceKind.OFFICIAL,
        reporting_org=clean(row.get("DonVi"), 200),
        provider_name=clean_name(row.get("NguoiCungCap_HoTen")),
        provider_role="veteran",
        provider_birth_year=year_of(row.get("NguoiCungCap_NamSinh")),
        provider_detail=detail[:300],
        provider_phone=clean(row.get("NguoiCungCap_DienThoai"), 60),
        provider_address=clean(row.get("NguoiCungCap_DiaChi"), 300),
        raw={k: v for k, v in row.items() if k != "STT"},
        collected_at=collected_at,
    )
    text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
    rec.search_text = " " + norm(f"{text} {rec.death_year or ''}") + " "  # bulk_create không gọi save()
    return rec


UPDATE_FIELDS = ["full_name", "hometown", "rank", "position", "enlist_date", "death_year", "death_date",
                 "death_reason", "death_place", "cemetery", "source_url", "source_kind", "reporting_org",
                 "provider_name", "provider_role", "provider_birth_year", "provider_detail", "provider_phone",
                 "provider_address", "raw", "collected_at", "search_text"]


class Command(BaseCommand):
    help = "Nhập dữ liệu liệt sĩ (cựu chiến binh cung cấp) từ CSV thu thập được"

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
            records[rec.source_ref] = rec  # ID trùng trong file: lấy dòng sau cùng
        self.stdout.write(f"Đọc {len(rows)} dòng, hợp lệ {len(records)}, bỏ qua {skipped} (thiếu tên hoặc ID).")
        no_year = sum(1 for r in records.values() if not r.death_year)
        no_home = sum(1 for r in records.values() if not r.hometown)
        self.stdout.write(f"Thiếu năm hy sinh: {no_year}; thiếu quê quán: {no_home}.")
        if dry_run:
            return

        existing = dict(MartyrRecord.objects.filter(source=SOURCE).values_list("source_ref", "pk"))
        new = [r for ref, r in records.items() if ref not in existing]
        upd = []
        for ref, r in records.items():
            if ref in existing:
                r.pk = existing[ref]
                upd.append(r)
        with transaction.atomic():
            MartyrRecord.objects.bulk_create(new, batch_size=batch)
            if upd:
                MartyrRecord.objects.bulk_update(upd, UPDATE_FIELDS, batch_size=batch)
        self.stdout.write(self.style.SUCCESS(
            f"Đã nhập {len(new)} bản ghi mới, cập nhật {len(upd)}. "
            "Chạy `python manage.py run_matching` để chuẩn hóa và so khớp."
        ))
