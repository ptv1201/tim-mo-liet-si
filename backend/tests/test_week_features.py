"""Test cho các tính năng báo cáo tuần: luật có căn cứ, đánh giá, nhập Excel, đăng bài một ô, liên hệ từ tìm kiếm."""
import io
import json
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from community.contact import DAILY_LIMIT
from community.models import ContactRequest, Notification, Post, PostImage, Profile, ReviewStatus
from community.roles import ADMIN_GROUP, set_moderator
from matching import pipeline
from matching.excel_import import ExcelImportError, import_file
from matching.extract import rule_extract
from matching.management.commands.evaluate_matching import GOLD, profile_from_dict
from matching.models import AuditLog, MartyrRecord, MatchItem, MatchPair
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


    def test_name_by_kinship(self):
        c = client_for(mk("chau"))
        for text, name in [("Tìm mộ ông nội tôi là Nguyễn Văn An, hy sinh 1972", "Nguyễn Văn An"),
                           ("chú ruột cháu tên lê văn bình hy sinh 1968 ở quảng trị", "Lê Văn Bình"),
                           ("Tìm mộ ông cháu Trần Văn Tài sinh 1948", "Trần Văn Tài"),
                           ("Mọi thông tin liên hệ: anh Phạm Văn Hùng, mộ ở Trường Sơn", "")]:
            f = c.post("/api/posts/parse/", {"text": text}, format="json").json()["fields"]
            self.assertEqual(f["martyr_name"], name, text)


class NotificationDeleteTests(TestCase):
    def test_delete_one_and_clear_read(self):
        u, other = mk("nd1"), mk("nd2")
        a = Notification.objects.create(user=u, kind="system", title="A")
        b = Notification.objects.create(user=u, kind="system", title="B", read_at=timezone.now())
        Notification.objects.create(user=u, kind="system", title="C")
        x = Notification.objects.create(user=other, kind="system", title="X", read_at=timezone.now())
        c = client_for(u)
        self.assertEqual(c.delete(f"/api/notifications/{x.pk}/").status_code, 404)  # không xóa được của người khác
        self.assertEqual(c.delete(f"/api/notifications/{a.pk}/").status_code, 204)
        self.assertEqual(c.post("/api/notifications/clear_read/").json()["deleted"], 1)
        self.assertEqual(list(Notification.objects.filter(user=u).values_list("title", flat=True)), ["C"])
        self.assertTrue(Notification.objects.filter(pk=x.pk).exists())
        self.assertFalse(Notification.objects.filter(pk=b.pk).exists())


class ModerationListTests(TestCase):
    def setUp(self):
        self.author = mk("tacgia")
        self.mod = mk("kd")
        set_moderator(self.mod, True)
        self.m = client_for(self.mod)

    def test_reject_once_then_resubmit_then_delete(self):
        p = Post.objects.create(author=self.author, kind="seeking", title="Bài thử", martyr_name="Lê Văn A",
                                review_status=ReviewStatus.PENDING)
        url = f"/api/mod/posts/{p.pk}/"
        self.assertEqual(self.m.post(url + "review/", {"action": "reject", "note": "Thiếu tên"}, format="json")
                         .status_code, 200)
        r = self.m.post(url + "review/", {"action": "reject", "note": "Lần 2"}, format="json")
        self.assertEqual(r.status_code, 400)  # đã trả về rồi: không trả về lần nữa
        self.assertEqual(Notification.objects.filter(user=self.author, title="Bài của bạn cần chỉnh sửa").count(), 1)
        # Người đăng sửa bài: vào lại hàng chờ, kiểm duyệt được báo
        r = client_for(self.author).patch(f"/api/posts/{p.pk}/", {"title": "Bài thử đã sửa"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        p.refresh_from_db()
        self.assertEqual(p.review_status, ReviewStatus.PENDING)
        self.assertTrue(Notification.objects.filter(user=self.mod, title__startswith="Bài đã sửa theo góp ý").exists())
        self.assertEqual(self.m.post(url + "delete/", {}, format="json").status_code, 400)  # cần lý do
        self.assertEqual(self.m.post(url + "delete/", {"note": "Bài thử"}, format="json").status_code, 204)
        self.assertFalse(Post.objects.filter(pk=p.pk).exists())
        self.assertTrue(Notification.objects.filter(user=self.author, title="Bài của bạn đã bị xóa").exists())

    def test_paging_and_date_filter(self):
        from datetime import timedelta
        for i in range(25):
            Post.objects.create(author=self.author, kind="seeking", title=f"B{i}", review_status=ReviewStatus.PENDING)
        old = Post.objects.filter(title="B0").first()
        Post.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
        r = self.m.get("/api/mod/posts/?status=pending").json()
        self.assertEqual((r["count"], len(r["results"]), bool(r["next"])), (25, 20, True))
        self.assertEqual(len(self.m.get("/api/mod/posts/?status=pending&page=2").json()["results"]), 5)
        since = (timezone.localdate() - timedelta(days=7)).isoformat()
        self.assertEqual(self.m.get(f"/api/mod/posts/?status=pending&date_from={since}").json()["count"], 24)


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
        n = Notification.objects.get(user=self.seeker, title="Đã kết nối liên hệ")
        self.assertIn("Zalo chủ bài", n.body)  # chuyển liên hệ thật: người tìm nhận liên hệ người đăng
        self.assertIn("0900000002", Notification.objects.get(user=self.owner, title="Đã kết nối liên hệ").body)
        sent = s.get("/api/contact-requests/?box=sent").json()["results"][0]
        self.assertIn("Zalo chủ bài", sent["shared_contact"])
        got = o.get("/api/contact-requests/?box=received").json()["results"][0]
        self.assertIn("0900000002", got["shared_contact"])

    def test_collected_data_has_no_contact_request(self):
        # Luật D11: bản ghi admin nhập và bài nhập từ Facebook chỉ để link gốc, không có yêu cầu liên hệ
        s = client_for(self.seeker)
        r = s.post("/api/contact-requests/", {"record_id": self.rec.pk, "message": "Xin liên hệ"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("bài/trang gốc", r.json()["detail"])
        fb = Post.objects.create(author=self.owner, kind="providing", title="Ảnh mộ", cemetery="NTLS A",
                                 review_status=ReviewStatus.APPROVED, external_source="Nhóm FB",
                                 external_url="https://www.facebook.com/groups/1/posts/2/")
        self.assertEqual(s.post("/api/contact-requests/", {"post_id": fb.pk, "message": "x"}, format="json")
                         .status_code, 400)
        self.assertEqual(s.get(f"/api/posts/{fb.pk}/").json()["contact_mode"], "link")
        self.assertEqual(s.get(f"/api/posts/{self.post.pk}/").json()["contact_mode"], "owner")
        self.assertEqual(s.get(f"/api/records/{self.rec.pk}/").json().get("provider_phone"), None)
        self.assertFalse(ContactRequest.objects.exists())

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
            Post.objects.create(author=self.owner, kind="providing", title=f"Z{i}", cemetery="NTLS",
                                review_status=ReviewStatus.APPROVED)
        codes = [s.post("/api/contact-requests/", {"post_id": p.pk, "message": "m"}, format="json").status_code
                 for p in Post.objects.filter(title__startswith="Z")]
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
        self.assertEqual(data["contact_mode"], "none")  # danh sách mộ Excel: không link, chỉ bước tiếp theo
        self.assertTrue(any("Khu A, hàng 3, mộ 12" in s for s in data["next_steps"]))
        self.assertTrue(any("Sở Nội vụ" in s for s in data["next_steps"]))
        self.ccb.source_url = "http://chinhsachquandoi.gov.vn/liet-si-ccb/2.htm"
        self.ccb.save()
        self.assertEqual(APIClient().get(f"/api/records/{self.ccb.pk}/").json()["contact_mode"], "link")

    def test_clean_facebook_link(self):
        from community.contact import clean_fb_url
        self.assertEqual(clean_fb_url("https://www.facebook.com/groups/49/posts/19/?comment_id=1&__cft__[0]=AZ"),
                         "https://www.facebook.com/groups/49/posts/19/")
        self.assertEqual(clean_fb_url("", "49"), "https://www.facebook.com/groups/49/")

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
        self.assertIn("url", data["other"])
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


@override_settings(DATA_JOB_SYNC=True)
class DataJobTests(TestCase):
    """Nút cập nhật dữ liệu nguồn của admin: cào lại nguồn / nhập file Excel, chạy như tác vụ nền."""

    def setUp(self):
        from django.contrib.auth.models import Group
        self.admin = mk("qt-data")
        self.admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        self.c = client_for(self.admin)

    def test_only_admin(self):
        mod = mk("kd-data")
        set_moderator(mod, True)
        self.assertEqual(client_for(mod).get("/api/mod/data-jobs/").status_code, 403)
        data = self.c.get("/api/mod/data-jobs/").json()
        self.assertEqual(data["state"], "idle")
        self.assertEqual({s["kind"] for s in data["sources"]}, {"nguoiduado", "chinhsachquandoi"})

    def test_excel_upload_runs_as_job(self):
        f = SimpleUploadedFile("ds.xlsx", messy_workbook())
        self.assertEqual(self.c.post("/api/mod/import/", {"file": f, "source": "", "dry_run": "0"}).status_code, 400)
        f.seek(0)
        r = self.c.post("/api/mod/import/", {"file": f, "source": "DS xã Hải Anh", "dry_run": "0"})
        self.assertEqual(r.status_code, 202, r.content)
        st = self.c.get("/api/mod/data-jobs/").json()
        self.assertEqual((st["state"], st["kind"]), ("done", "excel"), st)
        self.assertEqual(MartyrRecord.objects.filter(source="DS xã Hải Anh").count(), 3)
        self.assertEqual(st["result"]["new_records"], 3)

    def test_crawl_job_with_fake_crawler(self):
        """Chạy đúng đường đi thật (tiến trình con -> CSV -> lệnh nhập), thay crawler Selenium bằng script giả."""
        import sys
        import tempfile
        from pathlib import Path
        from unittest import mock
        from matching import data_jobs
        tmp = Path(tempfile.mkdtemp())
        (tmp / "fake_crawl.py").write_text(
            "import csv, sys\n"
            "out = sys.argv[sys.argv.index('--out') + 1]\n"
            "cols = ['STT','ID','URL','HoTenLietSi','QueQuan','NgayNhapNgu','CapBac','ChucVu','DonVi','NgayHiSinh',"
            "'LyDoHiSinh','DiaDiemHiSinh','NoiAnTang','NguoiCungCap_HoTen','NguoiCungCap_NamSinh',"
            "'NguoiCungCap_DienThoai','NguoiCungCap_DiaChi','NguoiCungCap_NamNhapNgu','NguoiCungCap_CapBac',"
            "'NguoiCungCap_ChucVu','NguoiCungCap_DonVi']\n"
            "w = csv.DictWriter(open(out, 'w', encoding='utf-8-sig', newline=''), fieldnames=cols)\n"
            "w.writeheader(); w.writerow({'STT': 1, 'ID': '99001', 'HoTenLietSi': 'Lê Văn Mới', 'QueQuan': 'Nghệ An',"
            " 'NgayHiSinh': '1972', 'NguoiCungCap_HoTen': 'CCB A', 'NguoiCungCap_DienThoai': '0912'})\n"
            "print('TIẾN ĐỘ trang 1/1: 1 dòng, 1 mới | tổng mới 1', flush=True)\n"
            "print('KẾT QUẢ: thêm 1 bản ghi mới', flush=True)\n", encoding="utf-8")
        src = {**data_jobs.SOURCES["chinhsachquandoi"], "script": "fake_crawl.py", "args": []}
        with mock.patch.object(data_jobs, "CRAWLER_DIR", tmp), mock.patch.object(data_jobs, "DATA_DIR", tmp), \
                mock.patch.dict(data_jobs.SOURCES, {"chinhsachquandoi": src}), \
                mock.patch.object(data_jobs, "crawler_python", return_value=sys.executable):
            r = self.c.post("/api/mod/data-jobs/", {"kind": "chinhsachquandoi"}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        st = self.c.get("/api/mod/data-jobs/").json()
        self.assertEqual(st["state"], "done", st.get("error"))
        self.assertEqual(st["result"]["crawl"], "Cào: thêm 1 bản ghi mới")
        rec = MartyrRecord.objects.get(source_ref="99001")
        self.assertEqual((rec.full_name, rec.provider_phone), ("Lê Văn Mới", "0912"))
        self.assertTrue(AuditLog.objects.filter(action="data_update").exists())

    def test_bad_kind(self):
        self.assertEqual(self.c.post("/api/mod/data-jobs/", {"kind": "x"}, format="json").status_code, 400)


class DeepSeekCallTests(TestCase):
    @override_settings(DEEPSEEK={"API_KEY": "sk-test", "BASE_URL": "https://api.deepseek.com",
                                 "MODEL": "deepseek-flash", "TIMEOUT": 5})
    def test_thinking_disabled_and_json_mode(self):
        """Mỗi lần gọi phải TẮT chế độ suy nghĩ (không trả tiền token suy luận) và yêu cầu JSON."""
        from unittest import mock
        from matching import llm
        fake = mock.Mock()
        fake.json.return_value = {"choices": [{"message": {"content": '{"name": "Nguyễn Văn An"}'}}],
                                  "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        with mock.patch("matching.llm.requests.post", return_value=fake) as post:
            self.assertEqual(llm.chat_json("sys", "text"), {"name": "Nguyễn Văn An"})
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["thinking"], {"type": "disabled"})
        self.assertEqual(body["model"], "deepseek-flash")
        self.assertEqual(body["response_format"], {"type": "json_object"})


@override_settings(DEEPSEEK={"API_KEY": "sk-test", "BASE_URL": "https://api.deepseek.com",
                             "MODEL": "deepseek-flash", "TIMEOUT": 5})
class StaleTokenLoginTests(TestCase):
    def test_login_ignores_stale_token(self):
        from django.test import Client
        u = mk("cu")
        u.set_password("MatKhau@2026")
        u.save()
        c = Client(HTTP_AUTHORIZATION="Token tokencuadaxoa0000000000000000000000000")
        r = c.post("/api/auth/login/", {"email": u.username, "password": "MatKhau@2026"},
                   content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("token", r.json())


class ImageReadingTests(TestCase):
    """Đọc ảnh bài đăng bằng DeepSeek (giả lập phản hồi, không gọi thật)."""

    def setUp(self):
        import tempfile
        self.media = tempfile.mkdtemp()
        from django.conf import settings
        # Khóa giả: llm.chat_json_image bị thay bằng mock, không gọi mạng. Không phụ thuộc biến môi trường máy chạy test.
        self.override = override_settings(MEDIA_ROOT=self.media,
                                          DEEPSEEK={**settings.DEEPSEEK, "API_KEY": "sk-test-gia"})
        self.override.enable()
        self.author = mk("fb-sys")

    def tearDown(self):
        self.override.disable()

    def post_with_images(self, n, **kw):
        p = Post.objects.create(author=self.author, review_status=ReviewStatus.APPROVED, **kw)
        for i in range(n):
            PostImage.objects.create(post=p, image=SimpleUploadedFile(f"a{i}.jpg", f"img{p.pk}-{i}".encode(),
                                                                      content_type="image/jpeg"))
        return p

    def run_reader(self, replies, **kw):
        from unittest import mock
        from matching import image_reader
        with mock.patch("matching.llm.chat_json_image", side_effect=replies) as call:
            stats = image_reader.read_posts(**kw)
        return stats, call

    def test_list_post_imports_graves_and_skips_blurry(self):
        p = self.post_with_images(3, kind="providing", title="Phần 7 Danh sách liệt sĩ tại Nghĩa trang Cam Chính")
        stats, _ = self.run_reader([
            {"kind": "bia_mo", "readable": True, "useful": True, "persons": [
                {"name": "NGUYỄN VĂN LỤC", "birth_year": 1948, "death_year": 1970, "hometown": "Hà Tĩnh"}]},
            {"kind": "bia_mo", "readable": False, "useful": False, "persons": []},          # ảnh mờ
            {"kind": "bia_mo", "readable": True, "useful": True, "persons": [{"name": "BÌNH", "birth_year": 1933}]},
        ])
        self.assertEqual((stats["read"], stats["useful"], stats["unreadable"]), (3, 1, 1))
        from matching.image_reader import LIST_SOURCE
        rec = MartyrRecord.objects.get(source=LIST_SOURCE)
        self.assertEqual((rec.full_name, rec.birth_year, rec.source_kind), ("Nguyễn Văn Lục", 1948, "community"))
        # Chạy lại: ảnh đã đọc không gọi DeepSeek nữa, không nhân đôi bản ghi
        _, call = self.run_reader([])
        self.assertEqual(call.call_count, 0)
        self.assertEqual(MartyrRecord.objects.filter(source=LIST_SOURCE).count(), 1)

    def test_seeking_post_enriched_only_with_matching_person(self):
        p = self.post_with_images(2, kind="seeking", title="Tìm mộ liệt sĩ Nguyễn Văn Hiền")
        self.run_reader([
            {"kind": "giay_bao_tu", "readable": True, "useful": True, "persons": [
                {"name": "Nguyễn Văn Hiền", "birth_year": 1949, "death_year": 1972, "hometown": "Đông Hưng, Thái Bình"}]},
            {"kind": "giay_bao_tu", "readable": True, "useful": True, "persons": [
                {"name": "Trần Văn Khác", "death_year": 1968}]},
        ])
        item = MatchItem.objects.get(post=p)
        self.assertEqual((item.norm_name, item.birth_year, item.death_year), ("nguyen van hien", 1949, 1972))
        self.assertIn("hung-yen", item.province_keys)
        self.assertFalse(MartyrRecord.objects.exists())  # bài tìm mộ không nhập thành bản ghi nguồn

    def test_misclassified_cemetery_post_imported_except_searched_person(self):
        # "GỬI VỀ QUÊ HƯƠNG NINH BÌNH" bị xếp là tìm mộ, nhưng ảnh là nhiều bia mộ: nhập như danh sách,
        # trừ người trùng tên bài đang tìm; ảnh của BÀI KHÁC không được tính vào bài này.
        other = self.post_with_images(1, kind="seeking", title="Tìm mộ bác Phạm Văn Một")
        p = self.post_with_images(3, kind="seeking", title="Gửi về quê hương Ninh Bình", body="Có cả bác Lê Văn Ba")
        bia = lambda n, y: {"kind": "bia_mo", "readable": True, "useful": True,
                            "persons": [{"name": n, "death_year": y, "hometown": "Ninh Bình"}]}
        self.run_reader([bia("Phạm Văn Một", 1970), bia("Lê Văn Ba", 1968), bia("Trần Văn Bốn", 1972),
                         bia("Đỗ Văn Năm", 1969)])
        from matching.image_reader import LIST_SOURCE
        recs = MartyrRecord.objects.filter(source=LIST_SOURCE)
        self.assertEqual(sorted(r.full_name for r in recs), ["Trần Văn Bốn", "Đỗ Văn Năm"])
        self.assertTrue(all(r.raw["post_id"] == p.pk for r in recs))
        self.assertEqual(MatchItem.objects.get(post=other).norm_name, "pham van mot")  # bài kia vẫn được bổ sung

    def test_mod_api_shows_readings(self):
        from django.contrib.auth.models import Group
        p = self.post_with_images(1, kind="seeking", title="Tìm mộ", review_status=ReviewStatus.PENDING) \
            if False else None
        p = Post.objects.create(author=self.author, kind="seeking", title="Tìm mộ bác", body="xem ảnh",
                                review_status=ReviewStatus.PENDING)
        PostImage.objects.create(post=p, image=SimpleUploadedFile("x.jpg", b"x", content_type="image/jpeg"))
        self.run_reader([{"kind": "giay_bao_tu", "readable": True, "useful": True, "text": "Gọi 0912345678",
                          "persons": [{"name": "Lê Văn Tám", "death_year": 1968}]}])
        mod = mk("kd-img")
        set_moderator(mod, True)
        data = client_for(mod).get(f"/api/mod/posts/{p.pk}/").json()
        r = data["image_readings"][0]
        self.assertEqual(r["persons"][0]["name"], "Lê Văn Tám")
        self.assertNotIn("0912345678", r["text"])  # đã che số điện thoại
