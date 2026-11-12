"""Bộ lọc tìm kiếm dùng chung cho bài đăng (người dùng cung cấp) và bản ghi liệt sĩ (nguồn chính thống).

`search_text` của cả hai bảng đều là văn bản đã bỏ dấu, có đệm khoảng trắng ở hai đầu, gồm cả
di vật và lời kể về vị trí chôn cất; nên gõ "tang da xep" vẫn tìm ra bài nhắc "tăng… đá xếp".
"""
from django.conf import settings
from django.db.models import Q

from matching.normalize import norm
from matching.places import PROVINCE_ALIASES


def apply_filters(qs, params, year_fields=("birth_year", "death_year")):
    if params.get("province"):
        # Lọc theo mã tỉnh hiện hành; tên cũ của tỉnh đó (trước sáp nhập) cũng khớp
        code = params["province"]
        pq = Q()
        for alias, codes in PROVINCE_ALIASES.items():
            if code in codes:
                pq |= Q(search_text__contains=f" {alias} ")
        qs = qs.filter(pq) if pq else qs.none()
    if params.get("unit"):
        qs = qs.filter(search_text__contains=f" {norm(params['unit'])} ")
    if params.get("year"):
        try:
            y = int(params["year"])
        except ValueError:
            y = None
        if y:
            yq = Q()
            for f in year_fields:
                yq |= Q(**{f: y})
            qs = qs.filter(yq)
    return qs


def apply_text_query(qs, q: str, default_order: str):
    q = norm(q or "")
    if not q:
        return qs.order_by(default_order)
    for token in q.split()[:8]:
        qs = qs.filter(search_text__contains=token)
    if settings.IS_POSTGRES:
        from django.contrib.postgres.search import TrigramSimilarity
        return qs.annotate(sim=TrigramSimilarity("search_text", q)).order_by("-sim", default_order)
    return qs.order_by(default_order)
