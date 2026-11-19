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


class FacebookImportTests(TestCase):
    def test_guess_kind(self):
        from community.management.commands.import_facebook import guess_kind
        self.assertEqual(guess_kind("Gia đình tha thiết mong tìm mộ liệt sĩ Nguyễn Văn A"), "seeking")
        self.assertEqual(guess_kind("THÔNG BÁO TÌM THÂN NHÂN LIỆT SĨ quê Hà Bắc"), "providing")
        self.assertEqual(guess_kind("Xin chia sẻ hình ảnh nghĩa trang liệt sĩ Trường Sơn"), "providing")

    def test_import_pending_with_source_and_images(self):
        from community.models import Post
        d = Path(tempfile.mkdtemp())
        (d / "images").mkdir()
        (d / "images" / "abc_1.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        with (d / "posts.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["MaBai", "NhomID", "ThuTu", "MaNguoiDang", "NoiDung", "SoAnh", "TepAnh", "LinkBai", "ThoiDiemThuThap"])
            w.writerow(["abc", "1", "1", "x", "Gia đình tôi có liệt sỹ Hoàng Tiến Tần, quê quán Móng Cái, sinh năm 1952, "
                        "hy sinh năm 1972. Liên hệ 0912345678", "1", "abc_1.jpg",
                        "https://www.facebook.com/groups/1/posts/2", ""])
        with self.settings(MEDIA_ROOT=tempfile.mkdtemp()):
            call_command("import_facebook", str(d))
            call_command("import_facebook", str(d))
        p = Post.objects.get(external_ref="abc")
        self.assertEqual(Post.objects.count(), 1)
        self.assertEqual(p.review_status, "pending")
        self.assertEqual((p.martyr_name, p.birth_year, p.death_year), ("Hoàng Tiến Tần", 1952, 1972))
        self.assertNotIn("0912345678", p.body)
        self.assertEqual(p.images.count(), 1)
        self.assertFalse(p.author.is_active)
        # Chưa duyệt thì không hiện công khai
        self.assertEqual(APIClient().get("/api/posts/").json()["count"], 0)


class MoLietSiImportTests(TestCase):
    def test_import_xlsx_builds_match_items_and_post_finds_grave(self):
        import openpyxl
        from community.models import Post
        from django.contrib.auth import get_user_model
        from matching.models import MatchPair
        hdr = ["Gốc", "Mã", "Họ Tên", "Họ", "Tên Đệm", "Tên", "Năm sinh", "Ngày hi sinh", "Quê quán", "Xã", "Huyện",
               "Tỉnh", "Đơn vị", "Cấp bậc", "Nghĩa trang", "Vị trí mộ"]
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append([None, None, None, 3])
        ws.append(hdr)
        ws.append(["", "1", "Nguyễn Văn Khuôn", "", "", "", "1949", "19/2/1971", "Mỹ Hương - Lương Tài - Hà Bắc",
                   "", "", "", "Chưa rõ", "Chưa rõ", "NTLS Mỹ Hương - Huyện Lương Tài - Bắc Ninh",
                   "Số mộ: 59 - Hàng: 8 - Lô: - Khu mộ:"])
        ws.append(["", "2", "( Vô danh )", "", "", "", "Chưa rõ", "1952", "Chưa rõ", "", "", "", "", "", "NTLS X", ""])
        ws.append(["", "3", "Nguyễn Văn Khuôn", "", "", "", "Chưa rõ", "1971", "Chưa rõ", "", "", "", "", "", "NTLS Y", ""])
        p = Path(tempfile.mkdtemp()) / "mo.xlsx"
        wb.save(p)
        call_command("import_mo_liet_si", str(p))
        call_command("import_mo_liet_si", str(p))  # chạy lại không nhân đôi
        recs = MartyrRecord.objects.filter(source__startswith="Danh sách mộ")
        self.assertEqual(recs.count(), 2)
        r = recs.get(source_ref="1")
        self.assertEqual((r.birth_year, r.death_year, r.grave_location), (1949, 1971, "Số mộ: 59 - Hàng: 8"))
        self.assertTrue(MatchItem.objects.filter(record=r, dirty=False).exists())
        # Bài tìm mộ có tên + năm sinh + quê -> khớp mộ số 1; mộ số 3 chỉ trùng tên + năm nên không vào hàng chờ
        u = get_user_model().objects.create_user("x@x.vn", "x@x.vn", "matkhau-dai-123")
        Post.objects.create(author=u, kind="seeking", title="Tìm bác Khuôn", martyr_name="Nguyễn Văn Khuôn",
                            birth_year=1949, death_year=1971, hometown_province="Hà Bắc", review_status="approved")
        pipeline.run()
        pending = MatchPair.objects.filter(status="pending")
        self.assertEqual({(pr.item_a.record or pr.item_b.record).source_ref for pr in pending}, {"1"})


class IncrementalImportTests(TestCase):
    """Nạp lại cùng một file chỉ thêm vài dòng: dữ liệu cũ không bị ghi lại."""
    HDR = ["Gốc", "Mã", "Họ Tên", "Họ", "Tên Đệm", "Tên", "Năm sinh", "Ngày hi sinh", "Quê quán", "Xã", "Huyện",
           "Tỉnh", "Đơn vị", "Cấp bậc", "Nghĩa trang", "Vị trí mộ"]

    def _file(self, rows):
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append([None, None, None, len(rows)])
        ws.append(self.HDR)
        for r in rows:
            ws.append(r)
        p = Path(tempfile.mkdtemp()) / "mo.xlsx"
        wb.save(p)
        return str(p)

    def _row(self, ref, name, year="1950", cemetery="NTLS Trường Sơn"):
        return ["", ref, name, "", "", "", year, "1972", "Hải Hậu - Nam Định", "", "", "", "E24", "", cemetery, ""]

    def _run(self, path):
        import io
        out = io.StringIO()
        call_command("import_mo_liet_si", path, stdout=out)
        return out.getvalue()

    def test_same_file_twice_writes_nothing_and_new_rows_only_added(self):
        rows = [self._row("1", "Nguyễn Văn An"), self._row("2", "Trần Văn Bình")]
        self._run(self._file(rows))
        r1 = MartyrRecord.objects.get(source_ref="1")
        stamp = r1.updated_at
        out = self._run(self._file(rows))
        self.assertIn("thêm 0, cập nhật 0, giữ nguyên 2", out)
        self.assertEqual(MartyrRecord.objects.get(source_ref="1").updated_at, stamp)  # không ghi lại

        out = self._run(self._file(rows + [self._row("3", "Lê Văn Cường")]))
        self.assertIn("thêm 1, cập nhật 0, giữ nguyên 2", out)
        self.assertEqual(MartyrRecord.objects.count(), 3)
        self.assertEqual(MatchItem.objects.filter(record__isnull=False).count(), 3)

    def test_changed_row_is_updated_and_rekeyed(self):
        self._run(self._file([self._row("1", "Nguyễn Văn An")]))
        item = MatchItem.objects.get(record__source_ref="1")
        old_version = item.version
        out = self._run(self._file([self._row("1", "Nguyễn Văn An", year="1951", cemetery="NTLS Đường 9")]))
        self.assertIn("thêm 0, cập nhật 1", out)
        r = MartyrRecord.objects.get(source_ref="1")
        self.assertEqual((r.birth_year, r.cemetery), (1951, "NTLS Đường 9"))
        item.refresh_from_db()
        self.assertNotEqual(item.version, old_version)
        self.assertEqual(item.birth_year, 1951)

    def test_rows_missing_from_new_file_are_kept(self):
        self._run(self._file([self._row("1", "Nguyễn Văn An"), self._row("2", "Trần Văn Bình")]))
        out = self._run(self._file([self._row("1", "Nguyễn Văn An")]))
        self.assertIn("1 bản ghi cũ không còn trong file (vẫn giữ)", out)
        self.assertEqual(MartyrRecord.objects.count(), 2)
