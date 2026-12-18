"""Công thức chấm điểm so khớp (0-100). Điểm do code quyết định, LLM chỉ góp ý.

Mỗi trường có trọng số; trường thiếu ở một trong hai bên thì không tính
(không cộng, không trừ), sau đó điểm được chuẩn hóa theo tổng trọng số có mặt
và nhân với hệ số độ phủ để cặp chỉ trùng mỗi tên không lên điểm cao.
"""
import re
import unicodedata
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .normalize import has_diacritics, norm, unit_area, unit_level
from .places import _HISTORIC_MEMBERS, distance_km

WEIGHTS = {
    "name": 35,
    "birth_year": 10,
    "death_year": 15,  # có ở 80–100% bản ghi và ít sai hơn năm sinh
    "province": 15,
    "district": 5,
    "commune": 5,
    "unit": 15,        # cùng phiên hiệu (trung đoàn, sư đoàn, đoàn 559…) là bằng chứng mạnh
    "parents": 5,
    "cemetery": 5,
    "place": 8,        # nơi hy sinh / địa bàn đơn vị gần nghĩa trang (luật M29)
}
# Năm sinh: khai tăng tuổi để nhập ngũ, tuổi mụ, âm/dương lịch -> lệch tới 5 năm vẫn có thể cùng người (luật M06)
BIRTH_YEAR_SIM = {0: 1.0, 1: 0.9, 2: 0.8, 3: 0.6, 4: 0.4, 5: 0.2}
# Năm hy sinh: chỉ lệch do ghi theo ngày báo tử / nhầm năm, nên chặt hơn (luật M26)
DEATH_YEAR_SIM = {0: 1.0, 1: 0.8, 2: 0.4}
MIDDLE_DIFF_SIM = 0.6  # cùng họ, cùng tên nhưng khác tên đệm: dưới 0,7 -> điểm tối đa 40 (luật M25)
FULL_COVERAGE_WEIGHT = 60  # tổng trọng số có mặt để không bị trừ độ phủ
MIN_NAME_SIMILARITY = 0.70  # dưới mức này, điểm bị chặn ở NAME_CAP
NAME_CAP = 40.0
NAME_ONLY_CAP = 45.0
WEAK_EVIDENCE_CAP = 55.0  # dưới ngưỡng hàng chờ (60): chỉ tên + một mốc năm thì chưa đủ
CONFLICT_CAP = 55.0  # mâu thuẫn nhiều hơn bằng chứng mạnh (luật M24)
# Luật M28: tên giống hệt khi bỏ dấu nhưng KHÁC DẤU thì không phải trùng tuyệt đối
ACCENT_GIVEN_SIM = 0.8    # khác dấu ở TÊN chính ("Tám"/"Tâm"): thường là hai tên khác nhau
ACCENT_OTHER_SIM = 0.9    # khác dấu ở họ / tên đệm ("Trí"/"Tri")
ACCENT_UNKNOWN_SIM = 0.95  # một bên viết không dấu: không xác nhận được dấu
# Luật M29: khoảng cách (km) giữa nơi hy sinh / địa bàn đơn vị và tỉnh có nghĩa trang -> độ hợp lý
PLACE_DISTANCE_SIM = ((60, 1.0), (150, 0.85), (300, 0.6), (600, 0.3))
PLACE_FAR_SIM = 0.1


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
    accent_names: list[str] = field(default_factory=list)
    death_area: set[str] = field(default_factory=set)
    cemetery_area: set[str] = field(default_factory=set)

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
            accent_names=[item.accent_name] if getattr(item, "accent_name", "") else [],
            death_area=set(getattr(item, "death_area", None) or ()),
            cemetery_area=set(getattr(item, "cemetery_area", None) or ()),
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
            accent_names=list(dict.fromkeys(self.accent_names + other.accent_names)),
            death_area=self.death_area | other.death_area,
            cemetery_area=self.cemetery_area | other.cemetery_area,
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
    # Họ và tên Việt trùng rất nhiều ("Nguyễn Văn An" 438 người), nên TÊN ĐỆM là phần phân biệt người:
    # cả hai đều ghi tên đệm mà khác nhau (Văn / Đình / Hữu / Thị) thì là người khác.
    # Một bên thiếu, hoặc tên đệm bên này nằm trong bên kia ("Văn Hữu" / "Hữu") thì vẫn coi là gần giống.
    if _middle_differs(xs, ys):
        s = min(s, MIDDLE_DIFF_SIM)
    return s


def _middle_differs(xs: list[str], ys: list[str]) -> bool:
    if len(xs) < 3 or len(ys) < 3 or xs[0] != ys[0] or xs[-1] != ys[-1]:
        return False
    mx, my = set(xs[1:-1]), set(ys[1:-1])
    return not (mx <= my or my <= mx)


def _name_rules(x: str, y: str) -> list[str]:
    """Mã luật (xem rules.py) đã tác động lên độ giống của hai họ tên."""
    xs, ys = x.split(), y.split()
    if not xs or not ys:
        return []
    out = []
    if xs[-1] == ys[-1] and xs[0] == ys[0] and fuzz.ratio(x, y) / 100 < 0.85 and not _middle_differs(xs, ys):
        out.append("M03")
    if xs[-1] != ys[-1]:
        out.append("M01")
    if len(xs) >= 2 and len(ys) >= 2 and xs[0] != ys[0]:
        out.append("M02")
    if _middle_differs(xs, ys):
        out.append("M25")
    return out


def _name_sim(a: list[str], b: list[str]) -> float:
    return max((_one_name_sim(x, y) for x in a for y in b), default=0.0)


def _best_names(a: list[str], b: list[str]) -> tuple[str, str]:
    return max(((x, y) for x in a for y in b), key=lambda p: _one_name_sim(*p), default=("", ""))


_TONES = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}  # huyền, sắc, ngã, hỏi, nặng


def _syllable_sig(word: str) -> tuple[str, str]:
    """(chữ cái kèm mũ/móc, dấu thanh) của một tiếng: "thủy" và "thuỷ" (đặt dấu kiểu cũ/mới) là một."""
    d = unicodedata.normalize("NFD", word)
    tone = "".join(ch for ch in d if ch in _TONES)
    return unicodedata.normalize("NFC", "".join(ch for ch in d if ch not in _TONES)), tone


def _accent_sim(a: list[str], b: list[str]) -> float | None:
    """Mức trần cho độ giống tên khi hai họ tên trùng nhau lúc bỏ dấu nhưng khác dấu (luật M28).
    None nếu không áp dụng (không có tên giữ dấu, hoặc có một cặp trùng cả dấu)."""
    caps = []
    for x in a:
        for y in b:
            xs, ys = x.split(), y.split()
            if len(xs) != len(ys) or [norm(w) for w in xs] != [norm(w) for w in ys]:
                continue
            if not has_diacritics(x) or not has_diacritics(y):
                caps.append(ACCENT_UNKNOWN_SIM if has_diacritics(x) != has_diacritics(y) else 1.0)
                continue
            diff = [i for i, (wx, wy) in enumerate(zip(xs, ys)) if _syllable_sig(wx) != _syllable_sig(wy)]
            if not diff:
                return None  # cùng tên, cùng dấu
            caps.append(ACCENT_GIVEN_SIM if len(xs) - 1 in diff else ACCENT_OTHER_SIM)
    return max(caps) if caps and max(caps) < 1.0 else None


def _area_distance_sim(src: set[str], dst: set[str]) -> float | None:
    dists = [d for x in src for y in dst if (d := distance_km(x, y)) is not None]
    if not dists:
        return None
    d = min(dists)
    return next((v for lim, v in PLACE_DISTANCE_SIM if d <= lim), PLACE_FAR_SIM)


def _place_sim(a: "Profile", b: "Profile") -> float | None:
    """Luật M29: nơi hy sinh (hoặc địa bàn quân khu / tỉnh đội) của bên này gần tỉnh có nghĩa trang / nơi hy sinh
    của bên kia thì hợp lý. Nghĩa trang ở chính quê quán (hài cốt đã đưa về quê) thì không dùng để so."""
    sims = []
    for x, y in ((a, b), (b, a)):
        src = x.death_area or unit_area(x.units)
        if not src:
            continue
        home = x.old_provinces | y.old_provinces
        targets = (y.cemetery_area - home) | y.death_area
        s = _area_distance_sim(src, targets)
        if s is not None:
            sims.append(s)
    return max(sims) if sims else None


def _year_sim(a: int | None, b: int | None, table: dict[int, float]) -> float | None:
    if not a or not b:
        return None
    return table.get(abs(a - b), 0.0)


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


def _by_level(units: set[str]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for u in units:
        out.setdefault(unit_level(u), set()).add(u)
    return out


def _unit_conflict(a: set[str], b: set[str]) -> bool:
    """Cùng một cấp đơn vị (cùng là trung đoàn "e…") mà khác số hiệu. Khác cấp (e24 với f304) không mâu thuẫn:
    trung đoàn 24 có thể thuộc sư đoàn 304."""
    la, lb = _by_level(a), _by_level(b)
    # Hòm thư đổi theo thời gian và chiến trường: khác số hòm thư không chứng minh là khác người
    return any(not (la[k] & lb[k]) for k in (la.keys() & lb.keys()) - {"ht", "htx"})


def _unit_sim(a: set[str], b: set[str]) -> float | None:
    """1,0 nếu trùng ít nhất một phiên hiệu; 0 nếu cùng cấp mà khác số; KHÔNG so được (None) nếu chỉ khác cấp."""
    if not a or not b:
        return None
    if a & b:
        return 1.0
    return 0.0 if _unit_conflict(a, b) else None


def conflicts(parts: dict, a: Profile, b: Profile) -> tuple[list[str], list[str]]:
    """Mâu thuẫn giữa hai hồ sơ: (mâu thuẫn cứng, mâu thuẫn mềm).

    Cứng: năm sinh lệch quá 5 năm, năm hy sinh lệch quá 2 năm, khác tỉnh hoàn toàn, khác huyện, cùng cấp đơn vị khác số hiệu, khác tên cha mẹ.
    Mềm: cùng tỉnh mới nhưng khác tỉnh cũ — mềm vì người khai sau 2025 có thể đã ghi theo tên tỉnh mới.
    Nghĩa trang khác KHÔNG tính là mâu thuẫn: hài cốt có thể đã được quy tập về nơi khác.
    """
    hard = []
    if parts["birth_year"] == 0.0:
        hard.append("birth_year")
    if parts["death_year"] == 0.0:
        hard.append("death_year")
    if parts["province"] == 0.0:  # khác tỉnh hoàn toàn (Cao Bằng / Cà Mau)
        hard.append("province")
    if parts["district"] is not None and parts["district"] < 0.5:
        hard.append("district")
    if a.units and b.units and _unit_conflict(a.units, b.units):
        hard.append("unit")
    if parts["parents"] is not None and parts["parents"] < 0.5:
        hard.append("parents")
    soft = ["province_old"] if parts["province"] == 0.3 else []
    return hard, soft


def score(a: Profile, b: Profile, use_place: bool = True) -> tuple[float, dict]:
    """use_place=False: cặp hai bản ghi nguồn (dọn trùng giữa các danh sách mộ) không dùng luật M29 — luật đó so
    nơi hy sinh của người được TÌM với nghĩa trang nơi tìm thấy mộ, không phải so hai bản chép của cùng một mộ."""
    parts: dict[str, float | None] = {
        "name": _name_sim(a.names, b.names) if a.names and b.names else None,
        "birth_year": _year_sim(a.birth_year, b.birth_year, BIRTH_YEAR_SIM),
        "death_year": _year_sim(a.death_year, b.death_year, DEATH_YEAR_SIM),
        "province": _province_sim(a, b),
        "district": _text_sim(a.district, b.district),
        "commune": _text_sim(a.commune, b.commune),
        "unit": _unit_sim(a.units, b.units),
        "parents": (
            max(fuzz.token_sort_ratio(x, y) / 100 for x in a.parents for y in b.parents)
            if a.parents and b.parents else None
        ),
        "cemetery": _cemetery_sim(a.cemetery, b.cemetery),
        "place": _place_sim(a, b) if use_place else None,
    }
    name_plain = parts["name"]
    accent_cap = _accent_sim(a.accent_names, b.accent_names) if parts["name"] is not None else None
    if accent_cap is not None and parts["name"] > accent_cap:
        parts["name"] = accent_cap
    present = {k: v for k, v in parts.items() if v is not None}
    avail = sum(WEIGHTS[k] for k in present)
    if not avail or "name" not in present:
        return 0.0, {"fields": parts, "available_weight": avail, "note": "thiếu tên", "rules": []}
    rules = ["M15", "M16", *_name_rules(*_best_names(a.names, b.names))]
    if parts["province"] is not None:
        rules.append("M08")
        if parts["province"] == 0.3:
            rules.append("M09")
        # Tập tỉnh cũ đúng bằng thành phần của một tỉnh hợp nhất -> người khai đã ghi tên hợp nhất (VD Hà Nam Ninh)
        for hist, members in sorted(_HISTORIC_MEMBERS.items()):
            if len(members) > 1 and members in (a.old_provinces, b.old_provinces):
                rules.append(f"M10:{hist}")
    if parts["birth_year"] is not None and 0 < parts["birth_year"] < 1:
        rules.append("M06")
    if parts["death_year"] is not None and parts["death_year"] < 1:
        rules.append("M26")
    if parts["unit"] is not None or (a.units and b.units):
        rules.append("M13")
    if parts["cemetery"] is not None:
        rules.append("M14")
    if accent_cap is not None:
        rules.append("M28")
    if parts["place"] is not None:
        rules.append("M29")
    raw = sum(WEIGHTS[k] * v for k, v in present.items()) / avail
    coverage = 0.6 + 0.4 * min(1.0, avail / FULL_COVERAGE_WEIGHT)
    total = 100 * raw * coverage
    # Năm sinh lệch nhiều hoặc khác tỉnh là dấu hiệu mạnh của hai người khác nhau
    if parts["name"] < MIN_NAME_SIMILARITY and total > NAME_CAP:
        rules.append("M17")
    if parts["name"] < MIN_NAME_SIMILARITY:
        total = min(total, NAME_CAP)
    # Chỉ trùng mỗi tên (tên phổ biến như "Nguyễn Văn An" rất nhiều) thì không đủ để đưa vào hàng chờ
    if len(present) == 1:
        if total > NAME_ONLY_CAP:
            rules.append("M18")
        total = min(total, NAME_ONLY_CAP)
    # Tên + một mốc năm (VD "Nguyễn Văn An, hy sinh 1972") trùng với hàng trăm người trong danh sách mộ:
    # cần thêm ít nhất một bằng chứng mạnh (quê, đơn vị, cha mẹ, nghĩa trang) hoặc trùng cả hai mốc năm.
    agree = {k for k, v in present.items() if k != "name" and v >= 0.85}
    strong = agree & {"province", "district", "commune", "unit", "parents", "cemetery"}
    if not strong and len(agree) < 2:
        if total > WEAK_EVIDENCE_CAP:
            rules.append("M19")
        total = min(total, WEAK_EVIDENCE_CAP)
    # Mâu thuẫn nhiều hơn bằng chứng mạnh (VD cùng tên, cùng năm nhưng khác huyện và khác trung đoàn):
    # chặn dưới ngưỡng hàng chờ; quét kỹ (ngưỡng 50) vẫn đưa lên để người duyệt xem.
    hard, soft = conflicts(parts, a, b)
    if (hard or soft) and len(strong) - len(hard) - 0.5 * len(soft) <= 0:
        if total > CONFLICT_CAP:
            rules.append("M24")
        total = min(total, CONFLICT_CAP)
    if parts["birth_year"] == 0.0 or parts["province"] == 0.0:
        rules.append("M20")
        total *= 0.75
    breakdown = {
        "fields": {k: (round(v, 3) if v is not None else None) for k, v in parts.items()},
        "available_weight": avail,
        "coverage": round(coverage, 3),
        "conflicts": hard + soft,
        "rules": list(dict.fromkeys(rules)),
    }
    if accent_cap is not None:
        breakdown["name_plain"] = round(name_plain, 3)  # độ giống tên khi bỏ dấu (trước luật M28)
    return round(total, 1), breakdown
