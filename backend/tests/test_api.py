from django.test import TestCase
from rest_framework.test import APIClient

from community.models import Notification, Post


class ApiTests(TestCase):
    def setUp(self):
        self.c = APIClient()

    def register(self, name):
        r = self.c.post("/api/auth/register/", {"email": f"{name}@x.vn", "password": "matkhau-dai-123",
                                                 "display_name": name, "accept_terms": True}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["token"]

    def auth(self, token):
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_register_requires_terms(self):
        r = self.c.post("/api/auth/register/", {"email": "a@x.vn", "password": "matkhau-dai-123",
                                                 "display_name": "a", "accept_terms": False}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_login(self):
        self.register("a")
        r = self.c.post("/api/auth/login/", {"email": "a@x.vn", "password": "matkhau-dai-123"}, format="json")
        self.assertEqual(r.status_code, 200)
        r = self.c.post("/api/auth/login/", {"email": "a@x.vn", "password": "sai"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_post_search_comment_notify_and_privacy(self):
        t1, t2 = self.register("thannhan"), self.register("khach")
        self.auth(t1)
        self.c.patch("/api/me/", {"phone": "0912345678"}, format="json")
        r = self.c.post("/api/posts/", {"kind": "seeking", "title": "Tìm mộ bác Lê Văn Tâm",
                                        "martyr_name": "Lê Văn Tâm", "hometown_province": "Quảng Bình",
                                        "birth_year": 1948}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        pid = r.json()["id"]
        self.assertEqual(r.json()["review_status"], "pending")
        self.assertNotIn("contact_info", r.json())
        # Chưa duyệt: người khác không thấy, tác giả vẫn thấy
        self.assertEqual(self.c.get("/api/posts/", {"mine": "1"}).json()["count"], 1)
        self.c.credentials()
        self.assertEqual(self.c.get("/api/posts/").json()["count"], 0)
        Post.objects.filter(pk=pid).update(review_status="approved")
        # Tìm không dấu
        r = self.c.get("/api/posts/", {"q": "le van tam"})
        self.assertEqual(r.json()["count"], 1)
        self.assertIn("warning", r.json())
        self.assertNotIn("0912345678", r.content.decode())
        self.assertNotIn("thannhan@x.vn", r.content.decode())
        # Lọc theo tỉnh mới: Quảng Bình nay thuộc Quảng Trị
        self.assertEqual(self.c.get("/api/posts/", {"province": "quang-tri"}).json()["count"], 1)
        self.assertEqual(self.c.get("/api/posts/", {"province": "ca-mau"}).json()["count"], 0)
        # Bình luận -> thông báo cho tác giả
        self.auth(t2)
        r = self.c.post(f"/api/posts/{pid}/comments/", {"body": "Tôi thấy tên bác ở nghĩa trang Đường 9"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Notification.objects.filter(kind="comment").count(), 1)
        # Người khác không sửa được bài
        self.assertEqual(self.c.patch(f"/api/posts/{pid}/", {"title": "x"}, format="json").status_code, 403)

    def test_scam_flag_and_block(self):
        t1, t2 = self.register("a"), self.register("b")
        self.auth(t2)
        r = self.c.post("/api/posts/", {"kind": "providing", "title": "Biết mộ",
                                        "body": "Tôi biết mộ, chuyển khoản phí 2 triệu sẽ chỉ"}, format="json")
        self.assertTrue(r.json()["scam_flag"])
        Post.objects.filter(pk=r.json()["id"]).update(review_status="approved")
        author_id = Post.objects.get(pk=r.json()["id"]).author_id
        self.auth(t1)
        self.assertEqual(self.c.get("/api/posts/").json()["count"], 1)
        self.c.post(f"/api/users/{author_id}/block/")
        self.assertEqual(self.c.get("/api/posts/").json()["count"], 0)

    def test_delete_account(self):
        t = self.register("xoa")
        self.auth(t)
        self.c.post("/api/posts/", {"kind": "seeking", "title": "t", "martyr_name": "A B"}, format="json")
        self.assertEqual(self.c.delete("/api/me/").status_code, 204)
        self.assertEqual(Post.objects.count(), 0)
