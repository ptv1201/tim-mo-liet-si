"""Gộp hàng loạt các cặp NGHI TRÙNG giữa hai bản ghi nguồn có điểm tuyệt đối (mặc định 100).

    python manage.py merge_duplicate_records                              # xem trước
    python manage.py merge_duplicate_records --apply --actor admin@demo.vn

"Gộp" = duyệt cặp (matching.services.approve): hai bản ghi được gom vào CHUNG một hồ sơ liệt sĩ (Case),
mỗi cặp ghi AuditLog "pair_approve". Không xóa bản ghi nào: dữ liệu gốc của từng nguồn vẫn giữ nguyên,
chỉ được nối với nhau. Gộp nhầm thì người duyệt tách lại được trong trang quản trị.

Chỉ lấy cặp đang CHỜ DUYỆT, cả hai bên đều là bản ghi nguồn, chấm bằng công thức hiện hành, điểm >= --min-score.
Điểm 100 nghĩa là mọi trường cả hai bên cùng có đều trùng khớp và đủ độ phủ (không bị trừ vì thiếu bằng chứng).
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from matching.models import MatchPair
from matching.normalize import is_nameless
from matching.services import ModerationError, approve

User = get_user_model()


class Command(BaseCommand):
    help = "Gộp cặp nghi trùng bản ghi – bản ghi có điểm tuyệt đối"

    def add_arguments(self, parser):
        parser.add_argument("--min-score", type=float, default=100.0)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--actor", default="")

    def handle(self, *args, min_score, apply, actor, **opts):
        qs = (MatchPair.objects.filter(status=MatchPair.Status.PENDING, item_a__kind="record", item_b__kind="record",
                                       scorer_version=settings.MATCHING["SCORER_VERSION"], score__gte=min_score - 0.05)
              .select_related("item_a__record", "item_b__record").order_by("pk"))
        pairs, unsafe = [], []
        for p in qs:
            a, b = p.item_a.record, p.item_b.record
            # Không gộp mộ không rõ tên ("02 đ/c không nhớ tên"); tên một chữ ("Cường") chỉ gộp khi cùng người khai
            one_word = min(len(p.item_a.norm_name.split()), len(p.item_b.norm_name.split())) < 2
            if is_nameless(a.full_name) or is_nameless(b.full_name) or (
                    one_word and not (a.provider_name and a.provider_name == b.provider_name)):
                unsafe.append(p)
            else:
                pairs.append(p)
        self.stdout.write(f"Cặp nghi trùng chờ duyệt có điểm ≥ {min_score:g}: {len(pairs) + len(unsafe)}; "
                          f"sẽ gộp {len(pairs)}, để người duyệt xem {len(unsafe)} (không rõ tên / tên một chữ khác người khai)")
        for p in pairs[:10]:
            a, b = p.item_a.record, p.item_b.record
            self.stdout.write(f"  #{p.pk}: {a.full_name} ({a.birth_year}–{a.death_year}, {a.hometown[:40]}) "
                              f"[{a.source[:20]}] = {b.full_name} [{b.source[:20]}]")
        if not apply:
            self.stdout.write(self.style.WARNING("Chỉ xem trước. Thêm --apply để gộp."))
            return
        user = User.objects.filter(username=actor).first() if actor else None
        if actor and user is None:
            raise CommandError(f"Không có tài khoản {actor}")
        done = skipped = 0
        note = f"Gộp hàng loạt cặp trùng bản ghi điểm ≥ {min_score:g}"
        for p in pairs:
            try:
                approve(p, user, note)
                done += 1
            except ModerationError:
                skipped += 1
        self.stdout.write(self.style.SUCCESS(f"Đã gộp {done} cặp (bỏ qua {skipped})."))
