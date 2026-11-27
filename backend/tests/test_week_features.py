"""Test cho các tính năng báo cáo tuần: luật có căn cứ, đánh giá, nhập Excel, đăng bài một ô, liên hệ từ tìm kiếm."""
import io
import json
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from community.contact import DAILY_LIMIT
from community.models import ContactRequest, Notification, Post, Profile, ReviewStatus
from community.roles import ADMIN_GROUP, set_moderator
from matching import pipeline
from matching.excel_import import ExcelImportError, import_file
from matching.extract import rule_extract
from matching.management.commands.evaluate_matching import GOLD, profile_from_dict
from matching.models import MartyrRecord, MatchPair
from matching.normalize import is_nameless
from matching.rules import RULES, explain
from matching.scoring import score

User = get_user_model()


def mk(name, phone=""):
    u = User.objects.create_user(username=f"{name}@x.vn", email=f"{name}@x.vn", password="matkhau-dai-123")
    Profile.objects.create(user=u, display_name=name, phone=phone)
    return u


def client_for(user):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.get_or_create(user=user)[0].key}")
    return c


class RuleTests(TestCase):
    def test_every_rule_has_reason_and_basis(self):
        for rid, r in RULES.items():
            self.assertTrue(r["reason"] and r["basis"] and r["effect"], rid)

    def test_score_records_rules_with_historic_detail(self):
        _, bd = score(profile_from_dict({"name": "Phạm Văn Đức", "death_year": 1979, "hometown": "Hà Nam Ninh"}),
                      profile_from_dict({"name": "Phạm Văn Đức", "death_year": 1979, "hometown": "Nam Định"}))
        self.assertIn("M10:ha nam ninh", bd["rules"])
        detail = next(r for r in explain(bd["rules"]) if r["id"] == "M10")
        self.assertIn("1976", detail["detail"])

    def test_old_province_conflict_is_capped(self):
        s, bd = score(profile_from_dict({"name": "Phạm Văn Hải", "birth_year": 1950, "death_year": 1972,
                                         "hometown": "Thái Bình"}),
                      profile_from_dict({"name": "Phạm Văn Hải", "birth_year": 1950, "death_year": 1972,
                                         "hometown": "Hưng Yên"}))
        self.assertLessEqual(s, 55)
        self.assertIn("M24", bd["rules"])
        self.assertIn("M09", bd["rules"])

    def test_different_unit_level_is_not_a_conflict(self):
        s, bd = score(profile_from_dict({"name": "Lê Văn Tư", "death_year": 1972, "hometown": "Nghệ An",
                                         "unit": "Trung đoàn 24"}),
                      profile_from_dict({"name": "Lê Văn Tư", "death_year": 1972, "hometown": "Nghệ An",
                                         "unit": "Sư đoàn 304"}))
        self.assertNotIn("unit", bd["conflicts"])

    def test_gold_set_regression(self):
        """Bộ cặp có nhãn phải đúng hết ở ngưỡng 60 (đổi công thức mà làm sai cặp nào thì test báo)."""
        for p in json.loads(GOLD.read_text(encoding="utf-8"))["pairs"]:
            s, _ = score(profile_from_dict(p["a"]), profile_from_dict(p["b"]))
            self.assertEqual(s >= 60, p["same"], f"{p['case']}: {s}")

    def test_rules_api(self):
        data = APIClient().get("/api/rules/").json()
        self.assertTrue(any(r["id"] == "D05" and "13/2023" in " ".join(r["basis"]) for r in data))

    def test_nameless_graves(self):
        for t in ("Lạc danh", "Khuyết danh", "Mộ LS chưa x.định tên", "Chưa rõ tên", "Vô danh", "Mộ tưởng niệm"):
            self.assertTrue(is_nameless(t), t)
        for t in ("Võ Danh", "Nguyễn Văn Lạc", "An Danh"):
            self.assertFalse(is_nameless(t), t)
        rec = MartyrRecord.objects.create(full_name="Lạc danh", source="x", source_ref="1", cemetery="NTLS A")
        item = pipeline.upsert_item_for_record(rec)
        self.assertEqual(item.norm_name, "")

    def test_cemetery_name_is_not_a_person(self):
        ent = rule_extract("Tôi chụp bia ở Nghĩa trang liệt sĩ Trường Sơn, bia ghi: Liệt sĩ Trần Văn Bình, sinh 1952")
        self.assertEqual(ent["name"], "Trần Văn Bình")


def messy_workbook() -> bytes:
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.title = "Ghi chú"
    ws = wb.create_sheet("DS")
    ws.append(["UBND XÃ HẢI ANH – DANH SÁCH LIỆT SĨ"])
    ws.append([])
    ws.append(["STT", "Họ", "Tên đệm", "Tên", "Năm sinh", "Xã", "Huyện", "Tỉnh", "Ngày hi sinh", "Nơi an táng"])
    ws.append([1, "Nguyễn", "Văn", "Hoạt", 1950.0, "Hải Anh", "Hải Hậu", "Nam Định", datetime(1972, 5, 3), "NTLS Trường Sơn"])
    ws.append([2, "Trần", "Thị", "Lan", "Chưa rõ", "", "", "Nam Định", "1968", "Chưa rõ"])
    ws.append([3, "Phạm", "Văn", "Đức", "1755", "", "", "Hà Nam Ninh", "20/11/1979", ""])
    ws.append(["Tổng cộng: 3"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class ExcelImportTests(TestCase):
    def test_messy_file_preview(self):
        res = import_file(messy_workbook(), "ds.xlsx", "Thử", dry_run=True)
        self.assertEqual((res.sheet, res.header_row), ("DS", 3))
        self.assertEqual(res.rows_ok, 3)
        self.assertEqual(res.skipped.get("dòng tổng/ghi chú"), 1)
        first = res.preview[0]
        self.assertEqual((first["full_name"], first["birth_year"], first["death_year"]), ("Nguyễn Văn Hoạt", 1950, 1972))
        self.assertEqual(res.preview[1]["birth_year"], None)  # "Chưa rõ"
        self.assertIn("1755", " ".join(res.warnings))
        self.assertEqual(MartyrRecord.objects.count(), 0)  # xem trước không ghi gì

    def test_apply_is_idempotent(self):
        import_file(messy_workbook(), "ds.xlsx", "Thử", dry_run=False)
        self.assertEqual(MartyrRecord.objects.filter(source="Thử").count(), 3)
        res = import_file(messy_workbook(), "ds.xlsx", "Thử", dry_run=False)
        self.assertEqual(res.sync["unchanged"], 3)
        self.assertEqual(MartyrRecord.objects.filter(source="Thử").count(), 3)
        rec = MartyrRecord.objects.get(full_name="Nguyễn Văn Hoạt")
        self.assertEqual(rec.verification, MartyrRecord.Verification.UNVERIFIED)

    def test_csv_and_errors(self):
        csv_bytes = "Họ và tên;Năm sinh;Quê quán\nLê Văn Tám;1945;Nghệ An\n".encode("utf-8-sig")  # kiểu "CSV UTF-8" của Excel
        res = import_file(csv_bytes, "a.csv", "CSV", dry_run=True)
        self.assertEqual(res.preview[0]["full_name"], "Lê Văn Tám")
        with self.assertRaises(ExcelImportError):
            import_file(b"x", "a.xls", "X")
        with self.assertRaises(ExcelImportError):
            import_file("Cột A,Cột B\n1,2\n".encode(), "a.csv", "X")

    def test_import_api_admin_only(self):
        admin = mk("quantri")
        from django.contrib.auth.models import Group
        admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        f = SimpleUploadedFile("ds.xlsx", messy_workbook())
        self.assertEqual(client_for(mk("u")).post("/api/mod/import/", {"file": f, "source": "Thử"}).status_code, 403)
        f.seek(0)
        r = client_for(admin).post("/api/mod/import/", {"file": f, "source": "Thử"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["dry_run"])


class QuickPostTests(TestCase):
    TEXT = ("Gia đình tôi tìm mộ liệt sĩ Nguyễn Văn Hoạt, sinh năm 1950, quê xã Hải Anh, huyện Hải Hậu, Nam Định. "
            "Đơn vị Trung đoàn 24, hy sinh năm 1972 tại Quảng Trị.")

    def test_parse_then_create_pending(self):
        c = client_for(mk("thannhan"))
        r = c.post("/api/posts/parse/", {"text": self.TEXT}, format="json").json()
        f = r["fields"]
        self.assertEqual((f["kind"], f["martyr_name"], f["birth_year"], f["death_year"]),
                         ("seeking", "Nguyễn Văn Hoạt", 1950, 1972))
        self.assertEqual((f["hometown_commune"], f["hometown_district"], f["hometown_province"]),
                         ("Hải Anh", "Hải Hậu", "Nam Định"))
        self.assertEqual(Post.objects.count(), 0)
        r = c.post("/api/posts/quick/", {"text": self.TEXT, "contact_info": "Zalo 09",
                                          "fields": {"martyr_name": "Nguyễn Văn Hoạt (Hoạch)"}}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        p = Post.objects.get()
        self.assertEqual(p.review_status, ReviewStatus.PENDING)
        self.assertEqual(p.body, self.TEXT)
        self.assertEqual(p.martyr_name, "Nguyễn Văn Hoạt (Hoạch)")
        self.assertEqual(p.contact_info, "Zalo 09")

    def test_warns_about_phone_and_short_text(self):
        c = client_for(mk("a"))
        r = c.post("/api/posts/parse/", {"text": self.TEXT + " Gọi 0912345678"}, format="json").json()
        self.assertTrue(any("điện thoại" in w for w in r["warnings"]))
        self.assertEqual(c.post("/api/posts/quick/", {"text": "tìm mộ"}, format="json").status_code, 400)


class ContactRequestTests(TestCase):
    def setUp(self):
        self.owner = mk("nguoidang", phone="0900000001")
        self.seeker = mk("nguoitim", phone="0900000002")
        self.mod = mk("kiemduyet")
        set_moderator(self.mod, True)
        self.post = Post.objects.create(author=self.owner, kind="providing", title="Mộ LS Trần Văn Bình",
                                        martyr_name="Trần Văn Bình", cemetery="NTLS Trường Sơn",
                                        review_status=ReviewStatus.APPROVED, contact_info="Zalo chủ bài")
        self.rec = MartyrRecord.objects.create(full_name="Lê Văn Tám", source="Nguồn A", source_ref="9",
                                               provider_phone="0988", provider_name="CCB Nguyễn B")

    def test_post_flow_owner_then_moderator(self):
        s = client_for(self.seeker)
        r = s.post("/api/contact-requests/", {"post_id": self.post.pk, "message": "Tôi là cháu liệt sĩ",
                                              "my_contact": "0900000002"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        body = json.dumps(r.json(), ensure_ascii=False)
        self.assertNotIn("0900000001", body)
        self.assertNotIn("Zalo chủ bài", body)
        rid = r.json()["id"]
        self.assertTrue(Notification.objects.filter(user=self.owner, data__contact_request_id=rid).exists())
        o = client_for(self.owner)
        received = o.get("/api/contact-requests/?box=received").json()["results"]
        self.assertEqual(received[0]["direction"], "received")
        self.assertNotIn("0900000002", json.dumps(received))  # người đăng cũng không thấy SĐT người tìm
        self.assertEqual(s.post(f"/api/contact-requests/{rid}/respond/", {"accept": True}, format="json")
                         .status_code, 400)  # người tìm không trả lời thay được
        r = o.post(f"/api/contact-requests/{rid}/respond/", {"accept": True}, format="json")
        self.assertEqual(r.json()["status"], "waiting_mod")
        m = client_for(self.mod)
        self.assertEqual(m.get("/api/mod/summary/").json()["contact_requests_waiting"], 1)
        item = m.get("/api/mod/contact-requests/").json()["results"][0]
        self.assertEqual(item["requester"]["contact"], "0900000002")
        self.assertEqual(item["target"]["owner"]["contact"], "Zalo chủ bài")
        self.assertEqual(m.post(f"/api/mod/contact-requests/{rid}/act/", {"action": "closed"}, format="json")
                         .status_code, 400)  # đóng phải có lý do
        r = m.post(f"/api/mod/contact-requests/{rid}/act/", {"action": "forwarded"}, format="json")
        self.assertEqual(r.json()["status"], "forwarded")
        self.assertTrue(Notification.objects.filter(user=self.seeker, title="Đã kết nối liên hệ").exists())

    def test_record_goes_straight_to_moderator(self):
        r = client_for(self.seeker).post("/api/contact-requests/", {"record_id": self.rec.pk, "message": "Xin liên hệ"},
                                         format="json")
        self.assertEqual(r.json()["status"], "waiting_mod")
        item = client_for(self.mod).get("/api/mod/contact-requests/").json()["results"][0]
        self.assertEqual(item["target"]["owner"]["phone"], "0988")
        self.assertEqual(client_for(self.seeker).get(f"/api/records/{self.rec.pk}/").json().get("provider_phone"), None)

    def test_limits(self):
        o = client_for(self.owner)
        self.assertEqual(o.post("/api/contact-requests/", {"post_id": self.post.pk, "message": "x"}, format="json")
                         .status_code, 400)  # bài của chính mình
        s = client_for(self.seeker)
        self.assertEqual(s.post("/api/contact-requests/", {"post_id": self.post.pk, "message": ""}, format="json")
                         .status_code, 400)
        s.post("/api/contact-requests/", {"post_id": self.post.pk, "message": "a"}, format="json")
        self.assertEqual(s.post("/api/contact-requests/", {"post_id": self.post.pk, "message": "b"}, format="json")
                         .status_code, 400)  # trùng yêu cầu đang mở
        for i in range(DAILY_LIMIT):
            MartyrRecord.objects.create(full_name=f"A{i}", source="Z", source_ref=str(i))
        codes = [s.post("/api/contact-requests/", {"record_id": r.pk, "message": "m"}, format="json").status_code
                 for r in MartyrRecord.objects.filter(source="Z")]
        self.assertEqual(codes[-1], 400)  # vượt giới hạn mỗi ngày
        self.assertEqual(ContactRequest.objects.filter(requester=self.seeker).count(), DAILY_LIMIT)

    def test_hidden_post_cannot_be_contacted(self):
        self.post.status = Post.Status.HIDDEN
        self.post.save()
        r = client_for(self.seeker).post("/api/contact-requests/", {"post_id": self.post.pk, "message": "x"},
                                         format="json")
        self.assertEqual(r.status_code, 400)


class ModMatchRulesTests(TestCase):
    def test_match_detail_explains_rules(self):
        mod = mk("kd")
        set_moderator(mod, True)
        author = mk("tn")
        Post.objects.create(author=author, kind="seeking", title="Tìm bác Đức", martyr_name="Phạm Văn Đức",
                            death_year=1979, birth_year=1955, hometown_province="Hà Nam Ninh",
                            review_status=ReviewStatus.APPROVED)
        MartyrRecord.objects.create(full_name="Phạm Văn Đức", birth_year=1955, death_year=1979,
                                    hometown="Ý Yên, Nam Định", source="Nguồn", source_ref="1")
        call_command("run_matching", "--full", verbosity=0)
        pair = MatchPair.objects.get()
        data = client_for(mod).get(f"/api/mod/matches/{pair.pk}/").json()
        ids = [r["id"] for r in data["rules"]]
        self.assertIn("M10", ids)
        self.assertIn("M21", ids)
        self.assertTrue(all(r["basis"] for r in data["rules"]))


class ContactModeTests(TestCase):
    """Luật D11: dữ liệu admin nhập không có tài khoản bên B."""

    def setUp(self):
        self.seeker = mk("nguoitim2")
        self.mod = mk("kd2")
        set_moderator(self.mod, True)
        self.grave = MartyrRecord.objects.create(full_name="Nguyễn Văn Hoạt", source="Danh sách mộ", source_ref="1",
                                                 cemetery="NTLS Trường Sơn", grave_location="Khu A, hàng 3, mộ 12")
        self.ccb = MartyrRecord.objects.create(full_name="Lê Văn Tám", source="CCB", source_ref="2",
                                               provider_phone="0988", provider_name="CCB Nguyễn B")

    def test_record_api_shows_mode_and_next_steps(self):
        data = APIClient().get(f"/api/records/{self.grave.pk}/").json()
        self.assertEqual(data["contact_mode"], "none")
        self.assertTrue(any("Khu A, hàng 3, mộ 12" in s for s in data["next_steps"]))
        self.assertTrue(any("Sở Nội vụ" in s for s in data["next_steps"]))
        self.assertEqual(APIClient().get(f"/api/records/{self.ccb.pk}/").json()["contact_mode"], "provider")

    def test_no_provider_becomes_verify_request(self):
        s, m = client_for(self.seeker), client_for(self.mod)
        r = s.post("/api/contact-requests/", {"record_id": self.grave.pk, "message": "Nhờ xác minh mộ bác tôi",
                                              "kind": "contact"}, format="json").json()
        self.assertEqual((r["kind"], r["status"]), ("verify", "waiting_mod"))
        url = f"/api/mod/contact-requests/{r['id']}/act/"
        self.assertEqual(m.post(url, {"action": "forwarded"}, format="json").status_code, 400)  # không có ai để chuyển
        self.assertEqual(m.post(url, {"action": "answered"}, format="json").status_code, 400)   # phải ghi kết quả
        r = m.post(url, {"action": "answered", "note": "Đã gọi ban quản lý: mộ đúng vị trí, bia ghi rõ tên."},
                   format="json").json()
        self.assertEqual(r["status"], "answered")
        self.assertTrue(Notification.objects.filter(user=self.seeker, title="Kết quả hỗ trợ xác minh").exists())

    def test_provider_must_consent_before_forward(self):
        r = client_for(self.seeker).post("/api/contact-requests/", {"record_id": self.ccb.pk, "message": "Xin liên hệ ạ"},
                                         format="json").json()
        self.assertEqual(r["kind"], "contact")
        m = client_for(self.mod)
        item = m.get("/api/mod/contact-requests/").json()["results"][0]
        self.assertTrue(item["needs_provider_consent"])
        url = f"/api/mod/contact-requests/{r['id']}/act/"
        resp = m.post(url, {"action": "forwarded"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("ĐỒNG Ý", resp.json()["detail"])
        r = m.post(url, {"action": "forwarded", "provider_consent": True}, format="json").json()
        self.assertEqual(r["status"], "forwarded")
        self.assertIsNotNone(r["provider_consent_at"])

    def test_match_with_grave_list_has_no_consent_step(self):
        from matching.services import approve, give_consent, ModerationError, send_notification
        author = mk("thannhan3")
        Post.objects.create(author=author, kind="seeking", title="Tìm bác Hoạt", martyr_name="Nguyễn Văn Hoạt",
                            birth_year=1950, death_year=1972, hometown_province="Nam Định",
                            review_status=ReviewStatus.APPROVED)
        self.grave.birth_year, self.grave.death_year, self.grave.hometown = 1950, 1972, "Hải Hậu, Nam Định"
        self.grave.save()
        call_command("run_matching", "--full", verbosity=0)
        pair = MatchPair.objects.get(item_b__record=self.grave) if MatchPair.objects.filter(
            item_b__record=self.grave).exists() else MatchPair.objects.get(item_a__record=self.grave)
        approve(pair, self.mod)
        send_notification(pair, self.mod)
        data = client_for(author).get("/api/matches/").json()["results"][0]
        self.assertEqual(data["other_contact_mode"], "none")
        self.assertTrue(data["next_steps"])
        with self.assertRaises(ModerationError):
            give_consent(pair, author)


class ScoreV8Tests(TestCase):
    """Công thức score-v8: tên đệm (M25), năm sinh khai tăng tuổi (M06), năm hy sinh (M26), đơn vị (M13)."""

    def s(self, a, b):
        return score(profile_from_dict(a), profile_from_dict(b))

    def test_middle_name_differs(self):
        s, bd = self.s({"name": "Nguyễn Văn Sơn", "birth_year": 1950, "death_year": 1972, "hometown": "Thanh Hóa"},
                       {"name": "Nguyễn Đình Sơn", "birth_year": 1950, "death_year": 1972, "hometown": "Thanh Hóa"})
        self.assertLessEqual(s, 40)
        self.assertIn("M25", bd["rules"])

    def test_enlist_age_inflation_tolerated(self):
        s, _ = self.s({"name": "Lê Văn Cường", "birth_year": 1952, "death_year": 1971, "hometown": "Nam Định"},
                      {"name": "Lê Văn Cường", "birth_year": 1949, "death_year": 1971, "hometown": "Nam Định"})
        self.assertGreaterEqual(s, 60)

    def test_death_year_far_is_conflict(self):
        s, bd = self.s({"name": "Đặng Văn Hòa", "birth_year": 1948, "death_year": 1968, "hometown": "Hải Dương"},
                       {"name": "Đặng Văn Hòa", "birth_year": 1948, "death_year": 1972, "hometown": "Hải Dương"})
        self.assertLess(s, 60)
        self.assertIn("death_year", bd["conflicts"])

    def test_unit_codes(self):
        from matching.normalize import unit_codes
        self.assertEqual(unit_codes("HT 810 860 A10 S21 Y27 C41"),
                         {"ht810", "ht860", "c41", "htx:810-860-a10-s21-y27-c41"})
        self.assertEqual(unit_codes("Hòm thư: 31440.XB"), {"ht31440"})
        self.assertEqual(unit_codes("559"), {"doan559"})
        self.assertEqual(unit_codes("Đoàn 559"), {"doan559"})
        self.assertEqual(unit_codes("Trung đoàn 559"), {"e559"})
        self.assertEqual(unit_codes("Huyện đội Vĩnh Linh"), {"hd:vinh linh"})
        self.assertEqual(unit_codes("Quân khu 5, Binh trạm 14"), {"qk5", "bt14"})

    def test_unit_levels(self):
        _, bd = self.s({"name": "Ngô Văn Phúc", "death_year": 1972, "unit": "Trung đoàn 48"},
                       {"name": "Ngô Văn Phúc", "death_year": 1972, "unit": "Sư đoàn 320"})
        self.assertIsNone(bd["fields"]["unit"])  # khác cấp: không so được
        _, bd = self.s({"name": "Ngô Văn Phúc", "death_year": 1972, "unit": "HT 810"},
                       {"name": "Ngô Văn Phúc", "death_year": 1972, "unit": "HT 860"})
        self.assertNotIn("unit", bd["conflicts"])  # hòm thư đổi theo thời gian
