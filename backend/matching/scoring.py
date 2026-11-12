"""Công thức chấm điểm so khớp (0-100). Điểm do code quyết định, LLM chỉ góp ý.

Mỗi trường có trọng số; trường thiếu ở một trong hai bên thì không tính
(không cộng, không trừ), sau đó điểm được chuẩn hóa theo tổng trọng số có mặt
và nhân với hệ số độ phủ để cặp chỉ trùng mỗi tên không lên điểm cao.
"""
from dataclasses import dataclass, field

from rapidfuzz import fuzz

WEIGHTS = {
    "name": 35,
    "birth_year": 10,
    "death_year": 10,
    "province": 15,
    "district": 5,
    "commune": 5,
    "unit": 10,
    "parents": 5,
    "cemetery": 5,
}
FULL_COVERAGE_WEIGHT = 60  # tổng trọng số có mặt để không bị trừ độ phủ
MIN_NAME_SIMILARITY = 0.70  # dưới mức này, điểm bị chặn ở NAME_CAP
NAME_CAP = 40.0
NAME_ONLY_CAP = 45.0


@dataclass
class Profile:
    names: list[str] = field(default_factory=list)
    birth_year: int | None = None
    death_year: int | None = None
    provinces: set[str] = field(default_factory=set)
    old_provinces: set[str] = field(default_factory=set)
    district: str = ""
    commune: str = ""
    units: set[str] = field(default_factory=set)
    parents: list[str] = field(default_factory=list)
    cemetery: str = ""

    @classmethod
    def from_item(cls, item) -> "Profile":
        return cls(
            names=item.all_names,
            birth_year=item.birth_year,
            death_year=item.death_year,
            provinces=item.province_set,
            old_provinces=set(item.old_provinces),
            district=item.district,
            commune=item.commune,
            units=set(item.units),
            parents=list(item.parents),
            cemetery=item.cemetery,
        )

    def merged(self, other: "Profile") -> "Profile":
        """Gộp hồ sơ (dùng cho case): hợp các tên/tỉnh/đơn vị, giữ giá trị đã có."""
        return Profile(
            names=list(dict.fromkeys(self.names + other.names)),
            birth_year=self.birth_year or other.birth_year,
            death_year=self.death_year or other.death_year,
            provinces=self.provinces | other.provinces,
            old_provinces=self.old_provinces | other.old_provinces,
            district=self.district or other.district,
            commune=self.commune or other.commune,
            units=self.units | other.units,
            parents=list(dict.fromkeys(self.parents + other.parents)),
            cemetery=self.cemetery or other.cemetery,
        )


def _name_sim(a: list[str], b: list[str]) -> float:
    best = 0.0
    for x in a:
        for y in b:
            s = fuzz.token_sort_ratio(x, y) / 100
            # Cùng tên (từ cuối) nhưng thiếu tên đệm: "nguyen van an" ~ "nguyen an"
            if x.split()[-1] == y.split()[-1] and x.split()[0] == y.split()[0]:
                s = max(s, 0.85)
            best = max(best, s)
    return best


def _year_sim(a: int | None, b: int | None) -> float | None:
    if not a or not b:
        return None
    d = abs(a - b)
    return {0: 1.0, 1: 0.7, 2: 0.4}.get(d, 0.0)


def _text_sim(a: str, b: str) -> float | None:
    if not a or not b:
        return None
    return fuzz.token_set_ratio(a, b) / 100


def _province_sim(a: Profile, b: Profile) -> float | None:
    if not (a.provinces and b.provinces):
        return None
    if not a.provinces & b.provinces:
        return 0.0
    # Cùng tỉnh mới (sau 2025) nhưng khác tỉnh cũ, VD Thái Bình vs Hưng Yên: nhiều khả năng khác nơi
    if a.old_provinces and b.old_provinces and not a.old_provinces & b.old_provinces:
        return 0.3
    return 1.0


def score(a: Profile, b: Profile) -> tuple[float, dict]:
    parts: dict[str, float | None] = {
        "name": _name_sim(a.names, b.names) if a.names and b.names else None,
        "birth_year": _year_sim(a.birth_year, b.birth_year),
        "death_year": _year_sim(a.death_year, b.death_year),
        "province": _province_sim(a, b),
        "district": _text_sim(a.district, b.district),
        "commune": _text_sim(a.commune, b.commune),
        "unit": (1.0 if a.units & b.units else 0.0) if a.units and b.units else None,
        "parents": (
            max(fuzz.token_sort_ratio(x, y) / 100 for x in a.parents for y in b.parents)
            if a.parents and b.parents else None
        ),
        "cemetery": _text_sim(a.cemetery, b.cemetery),
    }
    present = {k: v for k, v in parts.items() if v is not None}
    avail = sum(WEIGHTS[k] for k in present)
    if not avail or "name" not in present:
        return 0.0, {"fields": parts, "available_weight": avail, "note": "thiếu tên"}
    raw = sum(WEIGHTS[k] * v for k, v in present.items()) / avail
    coverage = 0.6 + 0.4 * min(1.0, avail / FULL_COVERAGE_WEIGHT)
    total = 100 * raw * coverage
    # Năm sinh lệch nhiều hoặc khác tỉnh là dấu hiệu mạnh của hai người khác nhau
    if parts["name"] < MIN_NAME_SIMILARITY:
        total = min(total, NAME_CAP)
    # Chỉ trùng mỗi tên (tên phổ biến như "Nguyễn Văn An" rất nhiều) thì không đủ để đưa vào hàng chờ
    if len(present) == 1:
        total = min(total, NAME_ONLY_CAP)
    if parts["birth_year"] == 0.0 or parts["province"] == 0.0:
        total *= 0.75
    breakdown = {
        "fields": {k: (round(v, 3) if v is not None else None) for k, v in parts.items()},
        "available_weight": avail,
        "coverage": round(coverage, 3),
    }
    return round(total, 1), breakdown
