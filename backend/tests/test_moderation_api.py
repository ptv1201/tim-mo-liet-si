from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from community.models import Notification, Post, Profile, Report
from community.roles import ADMIN_GROUP, set_moderator
from matching import pipeline
from matching.models import AuditLog, MartyrRecord, MatchPair

User = get_user_model()


def mk(name, **kw):
    u = User.objects.create_user(username=f"{name}@x.vn", email=f"{name}@x.vn", password="matkhau-dai-123", **kw)
    Profile.objects.create(user=u, display_name=name, phone="0900000000" if name == "thannhan" else "")
    return u


class ModerationApiTests(TestCase):
    def setUp(self):
        self.user, self.other = mk("thannhan"), mk("nguoibiet")
        self.mod = mk("kiemduyet")
        set_moderator(self.mod, True)
        self.admin = mk("quantri")
        from django.contrib.auth.models import Group
        self.admin.groups.add(Group.objects.get(name=ADMIN_GROUP))

    def client_for(self, user):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.get_or_create(user=user)[0].key}")
        return c

    def test_roles_in_me(self):
        self.assertEqual(self.client_for(self.user).get("/api/me/").json()["system_role"], "user")
        self.assertEqual(self.client_for(self.mod).get("/api/me/").json()["system_role"], "moderator")
        self.assertEqual(self.client_for(self.admin).get("/api/me/").json()["system_role"], "admin")

    def test_user_cannot_use_mod_or_admin_api(self):
        c = self.client_for(self.user)
        self.assertEqual(c.get("/api/mod/summary/").status_code, 403)
        self.assertEqual(c.get("/api/mod/posts/").status_code, 403)
        self.assertEqual(self.client_for(self.mod).get("/api/admin/users/").status_code, 403)

    def test_post_review_flow(self):
        c = self.client_for(self.user)
        r = c.post("/api/posts/", {"kind": "seeking", "title": "Tìm bác Hoàng Văn Nam", "martyr_name": "Hoàng Văn Nam",
                                   "relics": "một cái tăng, bi đông", "contact_info": "Zalo 0911",
                                   "burial_story": "chôn gần nhà thờ La Vang, xếp đá lên trên"}, format="json")
        pid = r.json()["id"]
        # Kiểm duyệt viên được báo có bài mới
        self.assertTrue(Notification.objects.filter(user=self.mod, data__post_id=pid).exists())
        m = self.client_for(self.mod)
        self.assertEqual(m.get("/api/mod/summary/").json()["pending_posts"], 1)
        listed = m.get("/api/mod/posts/").json()["results"]
        self.assertEqual(listed[0]["contact_info"], "Zalo 0911")  # chỉ kiểm duyệt viên thấy
        self.assertEqual(m.post(f"/api/mod/posts/{pid}/review/", {"action": "reject"}, format="json").status_code, 400)
        r = m.post(f"/api/mod/posts/{pid}/review/", {"action": "approve"}, format="json")
        self.assertEqual(r.json()["review_status"], "approved")
        self.assertTrue(AuditLog.objects.filter(action="post_approve", target_id=pid).exists())
        # Đã duyệt: tìm được theo di vật và lời kể (gõ không dấu)
        anon = APIClient()
        self.assertEqual(anon.get("/api/search/", {"q": "tang bi dong"}).json()["count_posts"], 1)
        self.assertEqual(anon.get("/api/search/", {"q": "nha tho la vang"}).json()["count_posts"], 1)
        # Tác giả sửa bài -> phải duyệt lại
        c.patch(f"/api/posts/{pid}/", {"body": "bổ sung"}, format="json")
        self.assertEqual(Post.objects.get(pk=pid).review_status, "pending")

    def test_match_review_in_app(self):
        a = Post.objects.create(author=self.user, kind="seeking", title="Tìm bác An", martyr_name="Nguyễn Văn An",
                                birth_year=1950, hometown_province="Nam Định", unit="E24", review_status="approved")
        b = Post.objects.create(author=self.other, kind="providing", title="Mộ bác An", martyr_name="Nguyễn Văn An",
                                birth_year=1950, hometown_province="Nam Định", unit="E24", cemetery="Trường Sơn",
                                review_status="approved")
        pipeline.run()
        m = self.client_for(self.mod)
        lst = m.get("/api/mod/matches/").json()["results"]
        self.assertEqual(len(lst), 1)
        self.assertEqual(lst[0]["kind"], "seeking_found")
        pid = lst[0]["id"]
        d = m.get(f"/api/mod/matches/{pid}/").json()
        self.assertEqual(len(d["rows"]), 10)  # + hàng "nơi hy sinh ↔ nghĩa trang" (M29)
        self.assertIn("contact", d["a"])
        r = m.post(f"/api/mod/matches/{pid}/act/", {"action": "approve_notify"}, format="json")
        self.assertEqual(r.json()["status"], "notified")
        self.assertEqual(Notification.objects.filter(kind="match").count(), 2)
        # Người dùng thấy kết quả khớp nhưng không thấy liên hệ bên kia
        mine = self.client_for(self.user).get("/api/matches/").json()["results"]
        self.assertEqual(mine[0]["other"]["id"], b.pk)
        self.assertNotIn("0900000000", str(mine))
        self.assertTrue(a.pk)

    def test_reports_resolve(self):
        p = Post.objects.create(author=self.other, kind="providing", title="Lừa", body="x", review_status="approved")
        Report.objects.create(reporter=self.user, post=p, reason="đòi tiền")
        m = self.client_for(self.mod)
        rep = m.get("/api/mod/reports/").json()["results"][0]
        r = m.post(f"/api/mod/reports/{rep['id']}/resolve/", {"action": "hide"}, format="json")
        self.assertEqual(r.json()["status"], "actioned")
        self.assertEqual(Post.objects.get(pk=p.pk).status, "hidden")

    def test_admin_grants_moderator_and_locks(self):
        adm = self.client_for(self.admin)
        r = adm.post(f"/api/admin/users/{self.other.pk}/act/", {"action": "make_moderator"}, format="json")
        self.assertEqual(r.json()["system_role"], "moderator")
        self.assertEqual(self.client_for(self.other).get("/api/mod/summary/").status_code, 200)
        Token.objects.get_or_create(user=self.user)
        r = adm.post(f"/api/admin/users/{self.user.pk}/act/", {"action": "lock"}, format="json")
        self.assertFalse(r.json()["is_active"])
        self.assertFalse(Token.objects.filter(user=self.user).exists())  # bị đăng xuất
        login = APIClient().post("/api/auth/login/", {"email": "thannhan@x.vn", "password": "matkhau-dai-123"},
                                 format="json")
        self.assertEqual(login.status_code, 400)
        self.assertEqual(adm.post(f"/api/admin/users/{self.admin.pk}/act/", {"action": "lock"},
                                  format="json").status_code, 400)

    def test_records_hide_provider_contact_and_filter_source(self):
        MartyrRecord.objects.create(full_name="Nguyễn Văn Hoạt", death_year=1968, hometown="Bắc Ninh",
                                    source="chinhsachquandoi.gov.vn", source_ref="18", provider_name="Ngô Tiến Trạc",
                                    provider_role="veteran", provider_phone="0987654321",
                                    raw={"HoTenLietSi": "Nguyễn Văn Hoạt", "NguoiCungCap_DienThoai": "0987654321"},
                                    source_url="http://chinhsachquandoi.gov.vn/chi-tiet-liet-si-ccb.htm?id=18")
        anon = APIClient()
        r = anon.get("/api/search/", {"q": "nguyen van hoat", "source": "official"}).json()
        self.assertEqual(r["count_records"], 1)
        self.assertEqual(r["count_posts"], 0)
        self.assertNotIn("0987654321", str(r))
        rec = r["results"][0]["record"]
        self.assertTrue(rec["source_url"].startswith("http"))
        self.assertEqual(rec["original"]["HoTenLietSi"], "Nguyễn Văn Hoạt")
        # Kiểm duyệt viên thấy liên hệ người cung cấp và xác minh được
        m = self.client_for(self.mod)
        self.assertEqual(m.get(f"/api/records/{rec['id']}/").json()["provider_phone"], "0987654321")
        r = m.post(f"/api/records/{rec['id']}/verify/", {"status": "verified"}, format="json")
        self.assertEqual(r.json()["verification"], "verified")
        self.assertEqual(APIClient().post(f"/api/records/{rec['id']}/verify/", {"status": "verified"},
                                          format="json").status_code, 401)

    def test_manual_matching_run_admin_only(self):
        Post.objects.create(author=self.user, kind="seeking", title="Tìm bác An", martyr_name="Nguyễn Văn An",
                            birth_year=1950, hometown_province="Nam Định", unit="E24", review_status="approved")
        Post.objects.create(author=self.other, kind="providing", title="Mộ bác An", martyr_name="Nguyễn Văn An",
                            birth_year=1950, hometown_province="Nam Định", unit="E24", cemetery="Trường Sơn",
                            review_status="approved")
        self.assertEqual(self.client_for(self.mod).post("/api/mod/matching/").status_code, 403)
        self.assertEqual(self.client_for(self.user).get("/api/mod/matching/").status_code, 403)
        adm = self.client_for(self.admin)
        st = adm.get("/api/mod/matching/").json()
        self.assertEqual(st["state"], "idle")
        self.assertGreaterEqual(st["pending"]["total"], 2)
        self.assertFalse(MatchPair.objects.exists())  # không tự quét nữa
        with self.settings(MATCHING_RUN_SYNC=True):
            r = adm.post("/api/mod/matching/", {"mode": "quick"}, format="json")
        self.assertEqual(r.status_code, 202)
        st = adm.get("/api/mod/matching/").json()
        self.assertEqual(st["state"], "done")
        self.assertEqual(st["pending"]["total"], 0)
        self.assertEqual(MatchPair.objects.filter(status="pending").count(), 1)
        self.assertTrue(AuditLog.objects.filter(action="matching_run").exists())

    def test_matching_run_rejects_concurrent(self):
        from matching.models import JobState
        from django.utils import timezone
        JobState.objects.create(key="manual_run", value={"state": "running", "started_at": timezone.now().isoformat()})
        r = self.client_for(self.admin).post("/api/mod/matching/", {"mode": "deep"}, format="json")
        self.assertEqual(r.status_code, 409)

    def test_run_killed_by_restart_is_released_quickly(self):
        """Máy chủ tắt giữa lượt quét: không còn nhịp tim -> sau ~90 giây nút quét mở lại (trước đây phải đợi 2 giờ)."""
        from datetime import timedelta
        from django.utils import timezone
        from matching.models import JobState
        started = (timezone.now() - timedelta(minutes=3)).isoformat()
        JobState.objects.create(key="manual_run", value={"state": "running", "mode": "deep", "started_at": started})
        adm = self.client_for(self.admin)
        st = adm.get("/api/mod/matching/").json()
        self.assertEqual(st["state"], "failed")
        self.assertIn("gián đoạn", st["error"])
        with self.settings(MATCHING_RUN_SYNC=True):
            self.assertEqual(adm.post("/api/mod/matching/", {"mode": "quick"}, format="json").status_code, 202)

    def test_run_with_fresh_heartbeat_stays_running_and_can_be_cancelled(self):
        from datetime import timedelta
        from django.utils import timezone
        from matching import runner
        from matching.models import JobState
        started = (timezone.now() - timedelta(minutes=10)).isoformat()
        JobState.objects.create(key="manual_run", value={"state": "running", "started_at": started})
        JobState.objects.create(key="manual_run_beat", value={"run": started, "ts": timezone.now().isoformat(),
                                                              "progress": "So khớp: 50 mục"})
        adm = self.client_for(self.admin)
        st = adm.get("/api/mod/matching/").json()
        self.assertEqual((st["state"], st["progress"], st["cancel_requested"]), ("running", "So khớp: 50 mục", False))
        st = adm.post("/api/mod/matching/", {"action": "cancel"}, format="json").json()
        self.assertTrue(st["cancel_requested"])
        self.assertTrue(JobState.objects.filter(key=runner.CANCEL_KEY, value__run=started).exists())

    def test_cancel_stops_pipeline_and_keeps_state(self):
        from matching import runner
        Post.objects.create(author=self.user, kind="seeking", title="Tìm bác An", martyr_name="Nguyễn Văn An",
                            birth_year=1950, hometown_province="Nam Định", review_status="approved")

        def boom(*a, **kw):
            kw["progress"]("match", 50)  # mô phỏng vòng quét báo tiến độ sau khi admin bấm Dừng
        orig = runner.pipeline.run
        runner.pipeline.run = lambda **kw: (runner.JobState.objects.update_or_create(
            key=runner.CANCEL_KEY, defaults={"value": {"run": runner._state()["started_at"]}}), boom(**kw))
        try:
            with self.settings(MATCHING_RUN_SYNC=True):
                self.client_for(self.admin).post("/api/mod/matching/", {"mode": "deep"}, format="json")
        finally:
            runner.pipeline.run = orig
        st = self.client_for(self.admin).get("/api/mod/matching/").json()
        self.assertEqual(st["state"], "cancelled")
        self.assertFalse(runner.JobState.objects.filter(key=runner.CANCEL_KEY).exists())


class DeepScanScopeTests(TestCase):
    def test_deep_scan_skips_unchanged_records(self):
        """Quét kỹ chỉ quét lại bài đăng; 600.000 mộ không đổi không bị quét lại (nguyên nhân treo)."""
        from matching.models import MatchItem
        u = mk("deep")
        for i in range(3):
            MartyrRecord.objects.create(full_name=f"Trần Văn Bình {i}", source="x", source_ref=str(i))
        Post.objects.create(author=u, kind="seeking", title="Tìm bác An", martyr_name="Nguyễn Văn An",
                            birth_year=1950, review_status="approved")
        pipeline.run()
        self.assertFalse(MatchItem.objects.filter(dirty=True).exists())
        stats = pipeline.run(nightly=True)
        self.assertEqual(stats["items"], 1)  # chỉ bài đăng, không phải 3 bản ghi
