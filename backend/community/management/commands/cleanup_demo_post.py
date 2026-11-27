"""Dọn dữ liệu của một bài đăng thử (demo) và mọi dấu vết nó để lại.

    python manage.py cleanup_demo_post 501            # xem trước, không xoá gì
    python manage.py cleanup_demo_post 501 --apply    # xoá thật

Xoá: bài đăng, ảnh, bình luận, đối tượng so khớp, mọi cặp khớp của bài (kể cả cặp đã gửi
thông báo / đã đồng ý chia sẻ liên hệ), thông báo nhắc tới bài hoặc các cặp đó, và hồ sơ
liệt sĩ (Case) nếu sau khi bỏ bài chỉ còn một thành viên. Bản ghi nguồn trong hồ sơ được
tách ra và đánh dấu "cần quét lại".

Trước khi xoá, toàn bộ dữ liệu bị xoá được lưu ra file JSON trong media/cleanup_backups/
để khôi phục nếu cần. Nhật ký thao tác (AuditLog) cũ được GIỮ NGUYÊN (không sửa lịch sử);
lệnh ghi thêm một dòng "demo_cleanup".
"""
import json
from pathlib import Path

from django.conf import settings
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from community.models import Notification, Post
from matching.models import AuditLog, Case, CaseMember, MatchItem, MatchPair


class Command(BaseCommand):
    help = "Xoá một bài đăng thử cùng cặp khớp, thông báo, hồ sơ liên quan (mặc định chỉ xem trước)."

    def add_arguments(self, parser):
        parser.add_argument("post_ids", nargs="+", type=int)
        parser.add_argument("--apply", action="store_true", help="Xoá thật (không có cờ này thì chỉ liệt kê)")

    def handle(self, *args, post_ids, apply, **opts):
        posts = list(Post.objects.filter(pk__in=post_ids))
        missing = set(post_ids) - {p.pk for p in posts}
        if missing:
            raise CommandError(f"Không có bài: {sorted(missing)}")

        items = list(MatchItem.objects.filter(post__in=posts))
        pairs = list(MatchPair.objects.filter(Q(item_a__in=items) | Q(item_b__in=items)))
        pair_ids = [p.pk for p in pairs]
        notif_q = Q(data__post_id__in=post_ids)
        for pid in pair_ids:  # JSONField __in trên SQLite không ổn định nên lặp từng id
            notif_q |= Q(data__match_id=pid)
        notifs = list(Notification.objects.filter(notif_q))
        cases = list(Case.objects.filter(items__in=items).distinct())

        self.stdout.write(f"Bài: {[f'#{p.pk} {p.title}' for p in posts]}")
        self.stdout.write(f"Cặp khớp: {len(pairs)} (đã gửi thông báo: "
                          f"{[p.pk for p in pairs if p.status == MatchPair.Status.NOTIFIED]})")
        self.stdout.write(f"Thông báo: {[n.pk for n in notifs]}")
        self.stdout.write(f"Hồ sơ liên quan: {[c.pk for c in cases]}")
        if not apply:
            self.stdout.write(self.style.WARNING("Chỉ xem trước. Thêm --apply để xoá."))
            return

        backup_dir = Path(settings.MEDIA_ROOT) / "cleanup_backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        objs = [*posts, *items, *pairs, *notifs, *cases,
                *CaseMember.objects.filter(case__in=cases)]
        path = backup_dir / f"demo_{'_'.join(map(str, post_ids))}_{stamp}.json"
        path.write_text(serializers.serialize("json", objs, indent=1, ensure_ascii=False), encoding="utf-8")

        with transaction.atomic():
            Notification.objects.filter(pk__in=[n.pk for n in notifs]).delete()
            for post in posts:
                post.delete()  # kéo theo ảnh, bình luận, MatchItem -> MatchPair, CaseMember (CASCADE)
            removed_cases = []
            for case in cases:
                left = list(case.items.all())
                if len(left) <= 1:
                    for it in left:
                        CaseMember.objects.filter(item=it).delete()
                        it.case = None
                        it.dirty = True
                        it.save(update_fields=["case", "dirty"])
                    removed_cases.append(case.pk)
                    case.delete()
                else:
                    case.items.update(dirty=True)
            AuditLog.objects.create(
                actor=None, action="demo_cleanup", target_type="post", target_id=post_ids[0],
                detail={"posts": post_ids, "pairs": len(pair_ids), "notified_pairs":
                        [p.pk for p in pairs if p.status == MatchPair.Status.NOTIFIED],
                        "notifications": [n.pk for n in notifs], "cases_removed": removed_cases,
                        "backup": path.name},
            )
        self.stdout.write(self.style.SUCCESS(f"Đã xoá. Bản sao lưu: {path}"))
