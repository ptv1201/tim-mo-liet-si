"""Công thức chấm điểm so khớp (0-100). Điểm do code quyết định, LLM chỉ góp ý.

Mỗi trường có trọng số; trường thiếu ở một trong hai bên thì không tính
(không cộng, không trừ), sau đó điểm được chuẩn hóa theo tổng trọng số có mặt
và nhân với hệ số độ phủ để cặp chỉ trùng mỗi tên không lên điểm cao.
"""
import re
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
WEAK_EVIDENCE_CAP = 55.0  # dưới ngưỡng hàng chờ (60): chỉ tên + một mốc năm thì chưa đủ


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


def _one_name_sim(x: str, y: str) -> float:
    """So hai họ tên theo cấu trúc tên Việt: HỌ + đệm + TÊN (chữ cuối là quan trọng nhất)."""
    xs, ys = x.split(), y.split()
    if not xs or not ys:
        return 0.0
    s = fuzz.ratio(x, y) / 100  # có xét thứ tự chữ (khác token_sort: "dinh ho" != "khac dinh")
    # Cùng họ + cùng tên nhưng thiếu/khác tên đệm: "nguyen van an" ~ "nguyen an"
    if xs[-1] == ys[-1] and xs[0] == ys[0]:
        s = max(s, 0.85)
    # Tên chính (đã bỏ dấu) phải trùng hẳn: tên Việt rất ngắn, khác 1 chữ cái là tên khác
    # ("Hồ"/"Thơ"/"Hảo", "Quỳnh"/"Luận"); "Neo"/"Nẹo" sau khi bỏ dấu vẫn trùng
    if xs[-1] != ys[-1]:
        s = min(s, 0.5)
    # Họ khác ("Thái" vs "Đinh", "Nguyễn" vs "Lý") khi cả hai đều ghi đủ họ tên
    if len(xs) >= 2 and len(ys) >= 2 and xs[0] != ys[0]:
        s = min(s, 0.65)
    return s


def _name_sim(a: list[str], b: list[str]) -> float:
    return max((_one_name_sim(x, y) for x in a for y in b), default=0.0)


def _year_sim(a: int | None, b: int | None) -> float | None:
    if not a or not b:
        return None
    d = abs(a - b)
    return {0: 1.0, 1: 0.7, 2: 0.4}.get(d, 0.0)


def _text_sim(a: str, b: str) -> float | None:
    if not a or not b:
        return None
    return fuzz.token_set_ratio(a, b) / 100


# Từ chung trong tên nghĩa trang: bỏ trước khi so, kẻo "Nghĩa trang 211" giống "Nghĩa trang liệt sĩ Trường Sơn"
_CEMETERY_STOP = re.compile(
    r"\b(nghia trang|ntls|liet si|quoc gia|qg|tinh|huyen|xa|thi tran|thanh pho|tp|thi xa|phuong|quan)\b")


def _cemetery_sim(a: str, b: str) -> float | None:
    ca = " ".join(_CEMETERY_STOP.sub(" ", a or "").split())
    cb = " ".join(_CEMETERY_STOP.sub(" ", b or "").split())
    if not ca or not cb:
        return None
    return fuzz.token_set_ratio(ca, cb) / 100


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
        "cemetery": _cemetery_sim(a.cemetery, b.cemetery),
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
    # Tên + một mốc năm (VD "Nguyễn Văn An, hy sinh 1972") trùng với hàng trăm người trong danh sách mộ:
    # cần thêm ít nhất một bằng chứng mạnh (quê, đơn vị, cha mẹ, nghĩa trang) hoặc trùng cả hai mốc năm.
    agree = {k for k, v in present.items() if k != "name" and v >= 0.85}
    strong = agree & {"province", "district", "commune", "unit", "parents", "cemetery"}
    if not strong and len(agree) < 2:
        total = min(total, WEAK_EVIDENCE_CAP)
    if parts["birth_year"] == 0.0 or parts["province"] == 0.0:
        total *= 0.75
    breakdown = {
        "fields": {k: (round(v, 3) if v is not None else None) for k, v in parts.items()},
        "available_weight": avail,
        "coverage": round(coverage, 3),
    }
    return round(total, 1), breakdown
