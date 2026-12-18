"""Luật D17: hai bản ghi chỉ được TỰ GỘP khi không có trường nào cả hai cùng ghi mà ghi KHÁC nhau.

Áp cho mọi lần máy tự gộp (M27 lúc quét, D15 lúc nạp, D16 duyệt hàng loạt). Người duyệt bấm "Trùng" thì vẫn gộp được
(người đã đối chiếu), màn duyệt hiện rõ trường mâu thuẫn.

"Khác nhau" tính sau khi bỏ khác biệt THUẦN CÁCH VIẾT, không bỏ khác biệt nội dung:
- hoa/thường, dấu câu, gạch nối, khoảng trắng ("Khai Sơn - Anh Sơn" = "Khai Sơn-Anh Sơn");
- vị trí dấu thanh kiểu cũ/mới ("Hoá" = "Hóa"), "sỹ" = "sĩ"; nhưng "Thạnh" ≠ "Thanh", "Bàn" ≠ "Bản";
- viết tắt, chữ chỉ cấp hành chính, chữ "nghĩa trang liệt sĩ" ở trường địa danh;
- nhãn ở vị trí mộ ("Hàng: D" và "Khu mộ: 6, Hàng mộ: D, Số mộ: 3": bên ít thông tin nằm trọn trong bên kia);
- cấp bậc viết tắt (H1 = hạ sĩ, B2 = binh nhì, AT = A trưởng);
- một bên ghi chi tiết hơn và CHỨA bên kia ("Điện Bàn" và "Điện Bàn, Quảng Nam"; "Bắc Khê, Thạch Khê, Thạch Hà" và
  "Thạch Khê, Thạch Hà, Hà Tĩnh": phần chung liền nhau, mỗi bên chỉ thêm cấp nhỏ hơn / lớn hơn);
- ngày tháng: so theo dãy số; chỉ ghi năm khớp với ngày đủ cùng năm; đảo ngày/tháng ("04/12/1968" = "12/4/1968");
- (sửa 17/12/2026) lỗi gõ ở một cấp địa danh khi các cấp còn lại khớp: "Hộp Đức, An Thụy, Hải Phòng" = "Hợp Đức, An
  Thụy, Hải Phòng" (chỉ khác dấu hoặc sai một chữ cái, đúng MỘT cấp, ít nhất một cấp khác khớp hẳn). "Tân Tiến" ≠ "Tiên
  Tiến" (sai hai chữ) và "Thạnh" ≠ "Thanh" khi không có cấp nào khác để đối chiếu;
- (sửa 17/12/2026) nghĩa trang viết liền/rời ("IAGRAI" = "Ia Grai"), hoặc tên bên này nằm trọn trong bên kia sau khi bỏ
  chữ chung ("Mộc Hóa, Long An" ⊂ "NTLS liên huyện Mộc Hóa & Kiến Tường, Long An");
- (sửa 17/12/2026) đơn vị: so theo phiên hiệu (D4 - E174 = D4E174 = tiểu đoàn 4, trung đoàn 174; "D2 Tỉnh đội Gia
  Lai" = "Tiểu đoàn 2"); tên chung "QĐNDVN", "Quân đội nhân dân Việt Nam" không mang thông tin đơn vị nên không tính;
- (sửa 17/12/2026) cấp bậc, chức vụ: "QĐNDVN" = "Quân đội" (bỏ đi), mã dính liền "H1AT" = "H1 AT".
Vẫn tính là khác: ngày hy sinh, vị trí mộ, năm sinh khác nhau; cấp bậc khác (H3 ≠ hạ sĩ); họ tên khác dấu (luật M28).
"""
import re
import unicodedata

TONES = {"̀": "2", "́": "1", "̉": "3", "̃": "4", "̣": "5"}

COMPARE_FIELDS = ("birth_year", "death_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
                  "death_reason", "death_place", "cemetery", "grave_location", "father_name", "mother_name")
PLACE_FIELDS = {"hometown", "death_place", "cemetery"}
DATE_FIELDS = {"enlist_date", "death_date"}
YEAR_FIELDS = {"birth_year", "death_year"}
RANK_FIELDS = {"rank", "position"}

_ABBR = [
    (r"\bntls\b", " "), (r"\bnghĩa trang liệt sĩ\b", " "), (r"\bnghĩa trang liệt sỹ\b", " "),
    (r"\bnghĩa trang\b", " "), (r"\bnt\b", " "), (r"\bqt\b", "quốc tế"), (r"\bqg\b", "quốc gia"),
    (r"\b(đắk|đăk|đak|dak|đác)\b", "đắk"),
]
_ADMIN = re.compile(r"\b(tỉnh|huyện|xã|thị xã|thị trấn|thành phố|tp|tx|tt|quận|phường|thôn|xóm|ấp|bản|khu phố)\b")
_RANK = [
    (r"\bh1\b", "hạ sĩ"), (r"\bh2\b", "trung sĩ"), (r"\bh3\b", "thượng sĩ"), (r"\bb1\b", "binh nhất"),
    (r"\bb2\b", "binh nhì"), (r"\bat\b", "a trưởng"), (r"\bbt\b", "b trưởng"), (r"\bct\b", "c trưởng"),
    (r"\bcs\b", "chiến sĩ"), (r"\bc/s\b", "chiến sĩ"), (r"\btiểu đội trưởng\b", "a trưởng"),
]
_ARMY = re.compile(r"\b(qđndvn|qđnd|qđ|quân đội nhân dân việt nam|quân đội nhân dân|quân đội|bộ đội)\b")
_UNIT_WORDS = [(r"\btiểu đoàn\s*", "d"), (r"\btrung đoàn\s*", "e"), (r"\bsư đoàn\s*", "f"), (r"\bđại đội\s*", "c")]
_UNIT_CODE = re.compile(r"(?<![a-zđ])([defc])\s*(\d+)")
_CEM_GENERIC = {"liên", "quốc", "gia", "và"}
_YI = re.compile(r"^(s|k|l|m|t|h|n|d|đ|v|x|r|b|ph|ch|th|tr|kh|gh|nh|ng)y$")


def _word(w: str) -> str:
    """Chữ đã chuẩn hóa: bỏ dấu thanh khỏi nguyên âm, ghi số thanh ở cuối ("hoá"/"hóa" -> "hoa1"); "sỹ" -> "si4"."""
    d = unicodedata.normalize("NFD", w)
    tone = "".join(TONES[c] for c in d if c in TONES)
    base = unicodedata.normalize("NFC", "".join(c for c in d if c not in TONES))
    base = _YI.sub(lambda m: m.group(1) + "i", base)
    return base + tone


_GRAVE_LABELS = {_word(w) for w in ("khu", "mộ", "hàng", "lô", "số", "phân", "khu mộ", "kh", "m", "h", "l", "k", "a", "vị", "trí")}


def _prep(value, field: str) -> str:
    s = unicodedata.normalize("NFC", str(value or "")).lower().strip()
    if field in PLACE_FIELDS:
        for pat, rep in _ABBR:
            s = re.sub(pat, rep, s)
        s = _ADMIN.sub(",", s)  # "xã Hải Thượng huyện Hải Lăng" -> hai cấp
    if field in RANK_FIELDS:
        s = _ARMY.sub(" ", s.replace("sỹ", "sĩ"))
        s = re.sub(r"\b(h[123]|b[12])(at|bt|ct|cs)\b", r"\1 \2", s)
        for pat, rep in _RANK:
            s = re.sub(pat, rep, s)
    return s


def canon(value, field: str = "") -> str:
    return " ".join(_word(w) for w in re.findall(r"\w+", _prep(value, field)))


def _province_groups():
    """Tỉnh gộp thời trước ↔ tỉnh hiện nay ("Nghệ Tĩnh" ⊇ "Hà Tĩnh", "Hải Hưng" ⊇ "Hưng Yên"): cùng một nơi, chỉ khác
    thời điểm ghi, nên không tính là khác."""
    from .places import _HISTORIC_MEMBERS
    groups = {g: set(m) for g, m in _HISTORIC_MEMBERS.items()}
    groups.setdefault("ha noi", set()).add("ha tay")
    return groups, {m: g for g, ms in groups.items() for m in ms}


_GROUPS, _MEMBER_OF = _province_groups()


def _parts(value, field: str) -> list[tuple]:
    """Các cấp địa danh theo thứ tự ghi: [(dạng chuẩn hóa, dạng không dấu)]."""
    from .normalize import norm
    out = []
    for p in re.split(r"[,;\-–/]+", _prep(value, field)):
        c = " ".join(_word(w) for w in re.findall(r"\w+", p))
        if c:
            out.append((c, norm(p).strip()))
    return out


def _same_part(p, q) -> bool:
    if p[0] == q[0] or p[0].replace(" ", "") == q[0].replace(" ", ""):  # viết liền/rời: "Iagrai" = "Ia Grai"
        return True
    return (p[1] in _GROUPS and _MEMBER_OF.get(q[1]) == p[1]) or (q[1] in _GROUPS and _MEMBER_OF.get(p[1]) == q[1])


def _typo(x: str, y: str) -> bool:
    """Hai dạng KHÔNG DẤU của một cấp địa danh giống nhau (chỉ khác dấu) hoặc lệch đúng một chữ cái (không phải chữ
    số), với tên từ 4 ký tự: "hop duc"/"hop duc", "thuong nghi"/"phuong nghi"."""
    if x == y:
        return True
    if min(len(x), len(y)) < 4 or abs(len(x) - len(y)) > 1:
        return False
    if len(x) == len(y):
        d = [(p, q) for p, q in zip(x, y) if p != q]
        return len(d) == 1 and not (d[0][0].isdigit() or d[0][1].isdigit())
    if len(x) > len(y):
        x, y = y, x
    return any(y[:i] + y[i + 1:] == x and not y[i].isdigit() for i in range(len(y)))


def _align(a: list, b: list, same):
    """Các cặp cấp tương ứng nếu một bên là dãy con (giữ thứ tự) của bên kia — bỏ qua cấp ở giữa: "xã Triệu Ái, Quảng
    Trị" ⊂ "xã Triệu Ái, huyện Triệu Phong, Quảng Trị" —, hoặc phần chung là đuôi bên này và đầu bên kia (mỗi bên chỉ
    thêm cấp nhỏ hơn ở đầu / lớn hơn ở cuối). None nếu không khớp được."""
    def sub(x, y):
        j, out = 0, []
        for p in x:
            while j < len(y) and not same(p, y[j]):
                j += 1
            if j == len(y):
                return None
            out.append((p, y[j]))
            j += 1
        return out
    for m in (sub(a, b), sub(b, a)):
        if m is not None:
            return m
    for x, y in ((a, b), (b, a)):
        for k in range(min(len(x), len(y)) - 1, 0, -1):
            if all(same(p, q) for p, q in zip(x[-k:], y[:k])):
                return list(zip(x[-k:], y[:k]))
    return None


def _chain_compatible(a: list, b: list) -> bool:
    if _align(a, b, _same_part) is not None:
        return True
    # Lỗi gõ ở đúng MỘT cấp, các cấp còn lại có ít nhất một cấp khớp hẳn (cùng huyện/tỉnh mà tên xã sai dấu)
    m = _align(a, b, lambda p, q: _same_part(p, q) or _typo(p[1], q[1]))
    if m is None:
        return False
    typos = sum(1 for p, q in m if not _same_part(p, q))
    return typos == 1 and len(m) - typos >= 1


def _unit_codes(value) -> tuple[set, str]:
    """(phiên hiệu đơn vị {"d4", "e174"}, phần chữ còn lại đã bỏ tên chung QĐNDVN)."""
    s = _ARMY.sub(" ", unicodedata.normalize("NFC", str(value or "")).lower())
    for pat, rep in _UNIT_WORDS:
        s = re.sub(pat, rep, s)
    codes = {f"{l}{int(n)}" for l, n in _UNIT_CODE.findall(s)}
    return codes, " ".join(_word(w) for w in re.findall(r"\w+", s))


def differs(field: str, a, b) -> bool:
    """True nếu cả hai cùng ghi trường này và ghi khác nhau (theo các quy ước ở đầu file)."""
    if a in (None, "") or b in (None, ""):
        return False
    if field in YEAR_FIELDS:
        return int(a) != int(b)
    if field in DATE_FIELDS:
        da, db = [int(x) for x in re.findall(r"\d+", str(a))], [int(x) for x in re.findall(r"\d+", str(b))]
        if da and db:
            if da == db or sorted(da) == sorted(db):
                return False
            short, long_ = sorted((da, db), key=len)
            return not (len(short) < len(long_) and long_[-len(short):] == short)
    if field == "grave_location":
        ta = set(canon(a).split()) - _GRAVE_LABELS
        tb = set(canon(b).split()) - _GRAVE_LABELS
        return bool(ta and tb) and not (ta <= tb or tb <= ta)
    if field == "unit":
        ua, ub = _unit_codes(a), _unit_codes(b)
        if not ua[1] or not ub[1]:  # một bên chỉ ghi tên chung (QĐNDVN): không có thông tin đơn vị
            return False
        if ua[0] and ub[0] and (ua[0] <= ub[0] or ub[0] <= ua[0]):
            return False
        if ua[1].replace(" ", "") == ub[1].replace(" ", ""):
            return False
    ca, cb = canon(a, field), canon(b, field)
    if not ca or not cb or ca == cb:
        return False
    if ca.replace(" ", "") == cb.replace(" ", ""):  # viết liền/rời: "IAGRAI" = "Ia Grai", "D4 - E174" = "D4E174"
        return False
    if field == "cemetery":
        ta, tb = set(ca.split()) - _CEM_GENERIC, set(cb.split()) - _CEM_GENERIC
        if min(len(ta), len(tb)) >= 2 and (ta <= tb or tb <= ta):
            return False
    if f" {ca} " in f" {cb} " or f" {cb} " in f" {ca} ":
        return False
    if field in PLACE_FIELDS:
        return not _chain_compatible(_parts(a, field), _parts(b, field))
    return True


def conflicting_fields(ra, rb) -> list[str]:
    """Các trường hai bản ghi cùng ghi nhưng ghi khác nhau (rỗng = được tự gộp)."""
    out = []
    if canon(ra.full_name) != canon(rb.full_name):
        out.append("full_name")
    for f in COMPARE_FIELDS:
        if differs(f, getattr(ra, f), getattr(rb, f)):
            out.append(f)
    return out


def case_conflicts(record, case) -> list[str]:
    """Trường mâu thuẫn giữa bản ghi sắp gộp và BẤT KỲ bản ghi nào đã có trong hồ sơ (gộp bắc cầu A~B, B~C mà A≠C)."""
    from .models import MartyrRecord
    if case is None:
        return []
    out = []
    for other in MartyrRecord.objects.filter(match_item__case=case).exclude(pk=record.pk):
        for f in conflicting_fields(record, other):
            if f not in out:
                out.append(f)
    return out
