import csv
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from matching import pipeline
from matching.management.commands.import_nguoiduado import (
    SOURCE, excel_or_text_date, parents, rank_and_position,
)
from matching.models import MartyrRecord, MatchItem
from matching.normalize import unit_codes

COLS = ["ID", "HoTenLietSi", "NamSinh", "QueQuan", "NgayNhapNgu", "CapBacChucVu", "DonVi", "NgayHySinh",
        "NoiHySinh", "NguoiThan", "TenNghiaTrang", "MaDonVi", "TenDonViGhiDanh", "QuanKhuQuanDoan", "Nguon",
        "URL", "Trang"]


class ParserTests(TestCase):
    def test_excel_date(self):
        self.assertEqual(excel_or_text_date("26396"), "07/04/1972")
        self.assertEqual(excel_or_text_date("--"), "")
        self.assertEqual(excel_or_text_date("13/03/1954"), "13/03/1954")

    def test_rank_position(self):
        self.assertEqual(rank_and_position("H1 - CS"), ("H1", "CS"))
        self.assertEqual(rank_and_position("Tiểu Đội Phó"), ("", "Tiểu Đội Phó"))

    def test_parents(self):
        self.assertEqual(parents("Tên cha: Phan Văn Đông Tên mẹ: Huỳnh Thị Tam"), ("Phan Văn Đông", "Huỳnh Thị Tam"))
        self.assertEqual(parents("Tên mẹ Dương Thị Miên Tên vợ: Cầu Thị Tiến"), ("", "Dương Thị Miên"))
        self.assertEqual(parents("Tên vợ: Nguyễn Thị Trị"), ("", ""))

    def test_unit_codes_from_real_format(self):
        self.assertEqual(unit_codes("c2, d1, e141, f7, qđ4"), {"c2", "d1", "e141", "f7", "qd4"})
        self.assertEqual(unit_codes("C244 F312"), {"c244", "f312"})


class ImportTests(TestCase):
    def _csv(self, rows):
        d = tempfile.mkdtemp()
        p = Path(d) / "ndd.csv"
        with p.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in rows:
                w.writerow({c: r.get(c, "--") for c in COLS})
        return p

    def test_import_is_idempotent_and_searchable(self):
        p = self._csv([
            {"ID": "1", "HoTenLietSi": "Đ/C Nguyễn Văn Hòa", "NamSinh": "1950", "QueQuan": "Thái Bình",
             "DonVi": "C244 F312", "NgayHySinh": "26396", "NoiHySinh": "Điện Biên", "CapBacChucVu": "H1 - CS",
             "NguoiThan": "Tên cha: Nguyễn Văn Lộc Tên vợ: Lê Thị Hoa", "TenNghiaTrang": "Đang tìm kiếm",
             "TenDonViGhiDanh": "Hồ sơ liệt sĩ Điện Biên Phủ", "QuanKhuQuanDoan": "Quân khu 2",
             "URL": "https://www.nguoiduado.vn/liet-si-theo-don-vi/x-1.html"},
            {"ID": "2", "HoTenLietSi": "--"},
        ])
        call_command("import_nguoiduado", str(p))
        call_command("import_nguoiduado", str(p))
        self.assertEqual(MartyrRecord.objects.filter(source=SOURCE).count(), 1)
        r = MartyrRecord.objects.get(source=SOURCE)
        self.assertEqual(r.full_name, "Nguyễn Văn Hòa")
        self.assertEqual((r.death_date, r.death_year), ("07/04/1972", 1972))
        self.assertEqual((r.rank, r.position), ("H1", "CS"))
        self.assertEqual(r.father_name, "Nguyễn Văn Lộc")
        self.assertEqual(r.cemetery, "")  # "Đang tìm kiếm" là trạng thái, không phải nghĩa trang
        self.assertEqual(r.source_kind, "community")
        pipeline.run(full=True)
        item = MatchItem.objects.get(record=r)
        self.assertEqual(set(item.units), {"c244", "f312"})
        self.assertIn("nguyen van loc", item.parents)
        c = APIClient()
        self.assertEqual(c.get("/api/search/", {"q": "le thi hoa", "source": "community"}).json()["count_records"], 1)
        self.assertEqual(c.get("/api/search/", {"q": "nguyen van hoa", "source": "official"}).json()["count_records"], 0)
