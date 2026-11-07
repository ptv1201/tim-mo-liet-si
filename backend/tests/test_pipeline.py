from django.contrib.auth import get_user_model
from django.test import TestCase

from community.models import Comment, Notification, Post, Profile
from matching import pipeline
from matching.models import Extraction, MartyrRecord, MatchItem, MatchPair
from matching.services import ModerationError, approve, give_consent, reject, send_notification

User = get_user_model()


def make_user(name, staff=False):
    u = User.objects.create_user(username=f"{name}@x.vn", email=f"{name}@x.vn", password="matkhau123", is_staff=staff)
    Profile.objects.create(user=u, display_name=name)
    return u


class PipelineTests(TestCase):
    def setUp(self):
        self.mod = make_user("mod", staff=True)
        self.u1, self.u2 = make_user("thannhan"), make_user("nguoibiet")
        self.seek = Post.objects.create(
            author=self.u1, kind="seeking", title="Tìm mộ bác Nguyễn Văn An",
            martyr_name="Nguyễn Văn An", birth_year=1950, death_year=1972,
            hometown_district="Hải Hậu", hometown_province="Nam Định", unit="Trung đoàn 24",
        )
        self.give = Post.objects.create(
            author=self.u2, kind="providing", title="Mộ liệt sĩ ở nghĩa trang Trường Sơn",
            body="Bia ghi liệt sĩ Nguyễn Văn An, sinh năm 1951, quê Hải Hậu, Hà Nam Ninh, đơn vị E24, hy sinh 1972",
            cemetery="Nghĩa trang Trường Sơn", grave_location="Khu B, hàng 3",
        )

    def _pair(self):
        return MatchPair.objects.get()

    def test_end_to_end_match_pending(self):
        stats = pipeline.run()
        self.assertEqual(stats["posts_rebuilt"], 2)
        pair = self._pair()
        self.assertEqual(pair.status, MatchPair.Status.PENDING)
        self.assertGreaterEqual(pair.score, 60)
        # Bài cung cấp chưa điền tên ở form: tên/năm/đơn vị lấy từ văn bản tự do
        give_item = MatchItem.objects.get(post=self.give)
        self.assertEqual(give_item.norm_name, "nguyen van an")
        self.assertIn("e24", give_item.units)
        self.assertIn("ninh-binh", give_item.province_keys)

    def test_second_run_does_no_work(self):
        pipeline.run()
        before = list(Extraction.objects.values_list("pk", "updated_at"))
        pair_ts = self._pair().updated_at
        stats = pipeline.run()
        self.assertEqual(stats["items"], 0)
        self.assertEqual(before, list(Extraction.objects.values_list("pk", "updated_at")))
        self.assertEqual(pair_ts, self._pair().updated_at)

    def test_rejected_not_reproposed(self):
        pipeline.run()
        reject(self._pair(), self.mod, "khác người")
        self.seek.body = "bổ sung: gia đình ở xóm 3"
        self.seek.save()
        pipeline.run()
        self.assertEqual(self._pair().status, MatchPair.Status.REJECTED)

    def test_approve_notify_once_and_case(self):
        pipeline.run()
        pair = self._pair()
        with self.assertRaises(ModerationError):
            send_notification(pair, self.mod)  # chưa duyệt
        approve(pair, self.mod)
        self.assertEqual(send_notification(pair, self.mod), 2)
        with self.assertRaises(ModerationError):
            send_notification(pair, self.mod)
        self.assertEqual(Notification.objects.filter(kind="match").count(), 2)
        a, b = pair.item_a, pair.item_b
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertIsNotNone(a.case_id)
        self.assertEqual(a.case_id, b.case_id)
        # Sửa bài sau khi đã gửi: trạng thái giữ nguyên
        self.seek.body = "cập nhật"
        self.seek.save()
        pipeline.run()
        self.assertEqual(self._pair().status, MatchPair.Status.NOTIFIED)

    def test_consent_flow_notifies_staff(self):
        pipeline.run()
        pair = self._pair()
        approve(pair, self.mod)
        send_notification(pair, self.mod)
        give_consent(pair, self.u1)
        self.assertFalse(Notification.objects.filter(user=self.mod, kind="contact").exists())
        give_consent(pair, self.u2)
        self.assertTrue(Notification.objects.filter(user=self.mod, kind="contact").exists())
        with self.assertRaises(ModerationError):
            give_consent(pair, make_user("nguoila"))

    def test_comment_info_enriches_old_post(self):
        other = Post.objects.create(author=self.u2, kind="providing", title="Mộ chưa rõ quê",
                                    martyr_name="Trần Văn Bình", cemetery="Nghĩa trang Đường 9")
        seek2 = Post.objects.create(author=self.u1, kind="seeking", title="Tìm bác Bình",
                                    martyr_name="Trần Văn Bình", unit="E95", birth_year=1949,
                                    hometown_province="Thái Bình")
        pipeline.run()
        p = MatchPair.objects.get(item_a__post__in=[other, seek2], item_b__post__in=[other, seek2])
        first = p.score
        Comment.objects.create(post=other, author=self.u1,
                               body="Theo sổ nghĩa trang thì bác thuộc đơn vị E95, sinh năm 1949")
        pipeline.run()
        p.refresh_from_db()
        self.assertGreater(p.score, first)

    def test_small_talk_comment_skipped(self):
        Comment.objects.create(post=self.seek, author=self.u2, body="Xin chia buồn cùng gia đình")
        pipeline.run()
        ex = Extraction.objects.get(source_type="comment")
        self.assertFalse(ex.relevant)

    def test_record_matching(self):
        MartyrRecord.objects.create(full_name="Nguyễn Văn An", birth_year=1950, death_year=1972,
                                    hometown="xã Hải Anh, huyện Hải Hậu, tỉnh Nam Định", unit="E24",
                                    cemetery="Nghĩa trang Trường Sơn", source="test", source_ref="1")
        pipeline.run()
        rec_item = MatchItem.objects.get(kind="record")
        seek_item = MatchItem.objects.get(post=self.seek)
        pair = MatchPair.objects.get(item_a__in=[rec_item, seek_item], item_b__in=[rec_item, seek_item])
        self.assertGreaterEqual(pair.score, 80)

    def test_hidden_post_excluded(self):
        self.give.status = Post.Status.HIDDEN
        self.give.save()
        pipeline.run()
        self.assertFalse(MatchPair.objects.exists())
