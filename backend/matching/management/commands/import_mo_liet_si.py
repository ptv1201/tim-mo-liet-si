"""Nhập danh sách mộ liệt sĩ (~600.000 dòng) từ file Excel.

    python manage.py import_mo_liet_si "../crawl_data/Danh_sach_liet_si 600.000_ok.xlsx"
    python manage.py import_mo_liet_si "<file>.xlsx" --limit 2000          # thử trước
    python manage.py import_mo_liet_si "<file>.xlsx" --source-kind official  # nếu xác nhận là dữ liệu nhà nước

Cột: Gốc, Mã, Họ Tên, Họ, Tên Đệm, Tên, Năm sinh, Ngày hi sinh, Quê quán, Xã, Huyện, Tỉnh, Đơn vị, Cấp bậc,
Nghĩa trang, Vị trí mộ. Dòng 1 là số dòng, dòng 2 là tiêu đề.

Đặc điểm dữ liệu (đã thống kê toàn file):
- "Chưa rõ" = trống. Chỉ ~16% có quê quán, ~9% có đơn vị; 100% có nghĩa trang, 82% có vị trí mộ.
- "Vô danh"/"Chưa rõ họ tên" (~2.000 dòng) bị bỏ qua vì không thể tìm theo tên.
- "Vị trí mộ" dạng "Số mộ: 106 - Hàng: - Lô: - Khu mộ:" -> bỏ các phần trống.
Hiệu năng: nhập theo lô (bulk) và dựng sẵn khóa so khớp (MatchItem) cho từng bản ghi, đánh dấu "không cần
quét" để lượt quét sau không phải xử lý lại 600.000 dòng; các BÀI ĐĂNG sẽ tự tìm tới các mộ này khi được quét.
Chạy lại được: mã đã có thì bỏ qua.
"""
import re
import time
from datetime import date, datetime, timezone as dt_tz
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from matching import pipeline
from matching.extract import stable_json_hash
from matching.models import MartyrRecord, MatchItem
from matching.normalize import norm, norm_name

from .import_lietsi_ccb import clean, clean_name, year_of

SOURCE = "Danh sách mộ liệt sĩ ~600.000 (file Excel)"
UNVERIFIED_NOTE = "Nguồn gốc file chưa được xác minh; cần đối chiếu với nghĩa trang hoặc cơ quan chức năng."
UNKNOWN = {"", "chưa rõ", "chua ro", "không rõ", "none", "chưa rõ họ tên"}
NAMELESS = {"vo danh", "chua ro ho ten", "chua ro", "khong ro", "khong ro ho ten", "an danh"}


def val(v, limit: int = 500) -> str:
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%d/%m/%Y")
    s = clean(str(v), limit)
    return "" if s.lower() in UNKNOWN else s


def grave_location(v) -> str:
    """'Số mộ: 106 - Hàng: - Lô: - Khu mộ:' -> 'Số mộ: 106'."""
    raw = str(v or "").strip()  # tách trên chuỗi gốc (clean() sẽ bỏ dấu ":" cuối)
    if raw.lower() in UNKNOWN:
        return ""
    parts = [p.strip() for p in re.split(r"\s*-\s*(?=[^-:]+:)", raw)]
    keep = [p for p in parts if p and not re.fullmatch(r"[^:]+:\s*", p)]
    return " - ".join(keep)[:120]


def martyr_name(v) -> str:
    raw = re.sub(r"\(\s*(?:bà|ông|bác|chú|anh)\s*\)", "", str(v or ""), flags=re.I)  # "( Bà ) Tiến" -> "Tiến"
    raw = re.sub(r"[()]", " ", raw)
    name = clean_name(raw)
    return "" if norm_name(name) in NAMELESS else name


class Command(BaseCommand):
    help = "Nhập danh sách mộ liệt sĩ ~600.000 dòng từ Excel (theo lô)"

    def add_arguments(self, parser):
        parser.add_argument("xlsx_path")
        parser.add_argument("--limit", type=int, default=0, help="Chỉ nhập N dòng đầu (thử)")
        parser.add_argument("--batch", type=int, default=5000)
        parser.add_argument("--source-kind", choices=["community", "official"], default="community",
                            help="Mặc định 'community' cho tới khi xác nhận nguồn gốc là cơ quan nhà nước")

    def handle(self, xlsx_path, limit, batch, source_kind, **_):
        import openpyxl
        path = Path(xlsx_path)
        if not path.exists():
            raise CommandError(f"Không thấy {path}")
        t0 = time.time()
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = ws.iter_rows(values_only=True)
        next(rows)  # dòng đếm
        header = [str(h or "").strip() for h in next(rows)]
        col = {h: i for i, h in enumerate(header)}
        for need in ("Mã", "Họ Tên", "Nghĩa trang"):
            if need not in col:
                raise CommandError(f"Thiếu cột '{need}' (tiêu đề: {header})")

        existing = set(MartyrRecord.objects.filter(source=SOURCE).values_list("source_ref", flat=True))
        collected_at = datetime.fromtimestamp(path.stat().st_mtime, tz=dt_tz.utc)
        stats = {"read": 0, "nameless": 0, "dup": 0, "existing": len(existing), "new": 0}
        buf: list[MartyrRecord] = []
        seen: set[str] = set()

        def g(row, name):
            i = col.get(name)
            return row[i] if i is not None and i < len(row) else None

        def flush():
            if not buf:
                return
            with transaction.atomic():
                created = MartyrRecord.objects.bulk_create(buf, batch_size=1000)
                items = []
                for r in created:
                    keys = pipeline.record_item_keys(r)
                    items.append(MatchItem(record=r, kind=MatchItem.Kind.RECORD, version=stable_json_hash(keys),
                                           dirty=False, active=bool(keys["norm_name"]), **keys))
                MatchItem.objects.bulk_create(items, batch_size=1000)
            stats["new"] += len(buf)
            buf.clear()
            self.stdout.write(f"  đã nhập {stats['new']:,} / đọc {stats['read']:,} dòng ({time.time() - t0:.0f}s)")

        for row in rows:
            if limit and stats["read"] >= limit:
                break
            stats["read"] += 1
            ref = val(g(row, "Mã"), 40)
            if not ref or ref in existing:
                continue
            if ref in seen:
                stats["dup"] += 1
                continue
            name = martyr_name(g(row, "Họ Tên"))
            if not name:
                stats["nameless"] += 1
                continue
            seen.add(ref)
            hometown = val(g(row, "Quê quán"), 300) or ", ".join(
                x for x in (val(g(row, "Xã")), val(g(row, "Huyện")), val(g(row, "Tỉnh"))) if x)
            death = val(g(row, "Ngày hi sinh"), 40)
            rec = MartyrRecord(
                full_name=name, birth_year=year_of(val(g(row, "Năm sinh"), 40)), hometown=hometown,
                unit=val(g(row, "Đơn vị"), 200), rank=val(g(row, "Cấp bậc"), 80),
                death_date=death, death_year=year_of(death),
                cemetery=val(g(row, "Nghĩa trang"), 500), grave_location=grave_location(g(row, "Vị trí mộ")),
                source=SOURCE, source_ref=ref, source_kind=source_kind,
                provider_name="Danh sách mộ liệt sĩ (Excel)", provider_role="",
                verification_note=UNVERIFIED_NOTE if source_kind == "community" else "",
                raw={"Mã": ref}, collected_at=collected_at,
            )
            text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
            years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
            rec.search_text = " " + norm(f"{text} {years}") + " "
            buf.append(rec)
            if len(buf) >= batch:
                flush()
        flush()
        # Các bản ghi đã có khóa so khớp: lượt quét sau không cần dựng lại 600.000 dòng
        pipeline._set_watermark("records", timezone.now())
        # Bài đăng đang mở cần tìm lại ứng viên trong kho mộ mới
        n_posts = MatchItem.objects.exclude(kind=MatchItem.Kind.RECORD).filter(active=True).update(dirty=True)
        self.stdout.write(self.style.SUCCESS(
            f"Xong sau {time.time() - t0:.0f}s: đọc {stats['read']:,} dòng, nhập mới {stats['new']:,}, "
            f"bỏ qua {stats['nameless']:,} vô danh/không rõ tên, {stats['dup']:,} mã trùng, "
            f"{stats['existing']:,} đã có. Đánh dấu {n_posts} bài đăng cần quét lại."
        ))
