"""Đọc ảnh đính kèm bài đăng bằng DeepSeek (xem matching/image_reader.py).

    python manage.py read_post_images --limit 10        # thử 10 ảnh chưa đọc
    python manage.py read_post_images                   # đọc mọi ảnh chưa đọc
    python manage.py read_post_images --post 311 --show # đọc ảnh của một bài, in chi tiết từng ảnh
    python manage.py read_post_images --reimport        # nhập lại danh sách từ kết quả đã đọc, không gọi API
    python manage.py read_post_images --reclean         # lọc lại kết quả đã đọc (bỏ chữ đoán ở chỗ mờ), không gọi API

Ảnh đã đọc không đọc lại (không tốn thêm tiền). Cần DEEPSEEK_API_KEY.
Mỗi ảnh tốn khoảng $0,0005–0,001 (giá cao điểm); ngoài giờ 8–11h, 13–17h thứ Hai–Sáu (giờ VN) rẻ một nửa.
"""
import json
import time

from django.core.management.base import BaseCommand, CommandError

from matching import image_reader, llm
from matching.models import ImageReading, JobState


class Command(BaseCommand):
    help = "Đọc ảnh bài đăng bằng DeepSeek, bổ sung hồ sơ bài và nhập ảnh danh sách liệt sĩ"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--post", type=int, action="append", help="Chỉ đọc ảnh của bài này (lặp lại được)")
        parser.add_argument("--show", action="store_true", help="In kết quả từng ảnh")
        parser.add_argument("--reimport", action="store_true",
                            help="Không đọc ảnh mới, chỉ nhập lại danh sách từ kết quả đã đọc (miễn phí)")
        parser.add_argument("--reclean", action="store_true",
                            help="Lọc lại kết quả đã đọc theo quy tắc mới (bỏ chữ đoán ở chỗ mờ), rồi nhập lại; miễn phí")

    def handle(self, *args, limit, post, show, reimport, reclean, **opts):
        if reimport or reclean:  # không gọi DeepSeek: dùng lại kết quả đã đọc
            from community.models import Post
            from matching import pipeline
            st = image_reader.reclean_readings() if reclean else image_reader.sync_list_records()
            post_ids = set(ImageReading.objects.values_list("image__post_id", flat=True).distinct())
            for p in Post.objects.filter(pk__in=post_ids).select_related("match_item"):
                pipeline.upsert_item_for_post(p)  # bổ sung lại hồ sơ so khớp từ kết quả đã lọc
            self.stdout.write(json.dumps(st, ensure_ascii=False))
            return
        if not llm.enabled():
            raise CommandError("Chưa có DEEPSEEK_API_KEY.")
        before = dict((JobState.objects.filter(key="llm_usage").first() or JobState(value={})).value.get("vision", {}))
        t0 = time.time()
        stats = image_reader.read_posts(limit or None, post, progress=lambda i, n: (
            self.stdout.write(f"  {i}/{n} ảnh ({time.time() - t0:.0f}s)") if i % 10 == 0 or i == n else None))
        after = (JobState.objects.filter(key="llm_usage").first() or JobState(value={})).value.get("vision", {})
        d = {k: after.get(k, 0) - before.get(k, 0) for k in ("calls", "prompt_tokens", "cache_hit_tokens",
                                                              "completion_tokens")}
        cost = ((d["prompt_tokens"] - d["cache_hit_tokens"]) * 0.30e-6 + d["cache_hit_tokens"] * 0.006e-6
                + d["completion_tokens"] * 1.20e-6)
        self.stdout.write(json.dumps(stats, ensure_ascii=False))
        self.stdout.write(f"Token: {d}; chi phí ước tính (giá cao điểm) ${cost:.4f}; {time.time() - t0:.0f}s")
        if show:
            qs = ImageReading.objects.select_related("image__post").order_by("-updated_at")
            qs = qs.filter(image__post_id__in=post) if post else qs[: (limit or 20)]
            for r in qs:
                self.stdout.write(f"\n— Ảnh {r.image_id} (bài #{r.image.post_id} “{r.image.post.title[:60]}”): "
                                  f"{r.get_kind_display()} | đọc được={r.readable} | hữu ích={r.useful} | {r.note}")
                for p in r.persons[:8]:
                    self.stdout.write("   • " + ", ".join(f"{k}={v}" for k, v in p.items() if v))
                if len(r.persons) > 8:
                    self.stdout.write(f"   … và {len(r.persons) - 8} người nữa")
