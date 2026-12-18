"""Chuẩn hóa văn bản tiếng Việt: bỏ dấu, chữ thường, chuẩn hóa địa danh và đơn vị."""
import re
import unicodedata

from .places import OLD_PROVINCE_OF, PROVINCE_ALIASES

_SPACES = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^0-9a-z\s]")


def strip_accents(text: str) -> str:
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def norm(text: str) -> str:
    """Bỏ dấu, chữ thường, bỏ ký tự đặc biệt, gộp khoảng trắng."""
    text = strip_accents(text or "").lower()
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


# "Đ/c Nguyễn Huế" -> "d c nguyen hue"; "Liệt sĩ: Cao Như Hà" -> "liet si cao nhu ha"
_NAME_PREFIXES = ("liet si ", "liet sy ", "ls ", "d c ", "dc ", "dong chi ", "ong ", "ba ", "chu ", "bac ", "anh ", "co ")


def norm_name(name: str) -> str:
    n = norm(name)
    changed = True
    while changed:
        changed = False
        for p in _NAME_PREFIXES:
            if n.startswith(p):
                n = n[len(p):]
                changed = True
    return n


# Mộ không rõ tên: "Lạc danh", "Khuyết danh", "Mộ LS chưa x.định tên", "Mộ tưởng niệm"… (luật M05)
_NAMELESS_NORM = re.compile(
    r"\b(lac danh|khuyet danh|tuong niem)\b|\b(chua|khong) (ro|biet|nho|xac dinh|x dinh)\b"
    # "02 đ/c không nhớ tên", "3 liệt sĩ…": bắt đầu bằng số lượng người
    r"|^\d+\s+(d c|dong chi|liet si|ls|nguoi)\b")
# "vô danh"/"ẩn danh" chỉ nhận khi có dấu, để không loại nhầm người tên thật "Võ Danh", "An Danh"
_NAMELESS_ACCENT = re.compile(r"(?i)\b(vô|ẩn) danh\b")


def is_nameless(name: str) -> bool:
    return bool(_NAMELESS_NORM.search(norm(name)) or _NAMELESS_ACCENT.search(name or ""))


def given_name(normalized_name: str) -> str:
    """Tên (từ cuối) của họ tên đã chuẩn hóa, dùng làm khóa chỉ mục."""
    parts = normalized_name.split()
    return parts[-1] if parts else ""


def split_aliases(text: str) -> list[str]:
    if not text:
        return []
    return [a for a in (norm_name(p) for p in re.split(r"[,;/|]| hoặc | hay ", text)) if a]


# Các tiền tố hành chính cần bỏ trước khi so sánh địa danh
_ADMIN_PREFIX = re.compile(
    r"^(tinh|thanh pho|tp|huyen|quan|thi xa|tx|xa|phuong|thi tran|tt)\s+"
)


def norm_place(text: str) -> str:
    n = norm(text)
    prev = None
    while prev != n:
        prev = n
        n = _ADMIN_PREFIX.sub("", n)
    return n


def province_keys(text: str) -> set[str]:
    """Trả về tập mã tỉnh hiện hành (34 tỉnh sau sáp nhập 2025) mà địa danh có thể chỉ tới.

    Tên tỉnh cũ (trước 2025, kể cả tên thời kỳ 1976-1997 như "Hà Nam Ninh")
    được ánh xạ sang một hoặc nhiều tỉnh mới.
    """
    n = " " + norm(text) + " "
    found: set[str] = set()
    # Ưu tiên khớp chuỗi dài trước ("ha nam ninh" trước "ha nam")
    for alias in sorted(PROVINCE_ALIASES, key=len, reverse=True):
        token = " " + alias + " "
        if token in n:
            found |= PROVINCE_ALIASES[alias]
            n = n.replace(token, " | ")
    return found


def old_province_keys(text: str) -> set[str]:
    """Tập tỉnh cũ (63 tỉnh trước 2025) mà địa danh chỉ tới; "Hà Nam Ninh" -> {ha nam, nam dinh, ninh binh}."""
    n = " " + norm(text) + " "
    found: set[str] = set()
    for alias in sorted(PROVINCE_ALIASES, key=len, reverse=True):
        token = " " + alias + " "
        if token in n:
            found |= OLD_PROVINCE_OF[alias]
            n = n.replace(token, " | ")
    return found


_UNIT_PATTERNS = [
    (re.compile(r"\b(?:trung doan|e)\s*(\d+[a-z]?)\b"), "e"),
    (re.compile(r"\b(?:su doan|f)\s*(\d+[a-z]?)\b"), "f"),
    (re.compile(r"\b(?:tieu doan|d)\s*(\d+[a-z]?)\b"), "d"),
    (re.compile(r"\b(?:lu doan)\s*(\d+[a-z]?)\b"), "ld"),
    (re.compile(r"\b(?:dai doan)\s*(\d+[a-z]?)\b"), "dd"),
    (re.compile(r"\b(?:quan doan|qd)\s*(\d+[a-z]?)\b"), "qd"),  # "qđ4" -> "qd4"
    (re.compile(r"\b(?:c|dai doi)\s*(\d+[a-z]?)\b"), "c"),
    (re.compile(r"\b(?:quan khu|qk)\s*(\d+)\b"), "qk"),
    (re.compile(r"\b(?:binh tram|bt)\s*(\d+)\b"), "bt"),
    # "Đoàn 559" (bộ đội Trường Sơn), "Đoàn 125"… nhưng không phải trung/sư/tiểu/lữ/đại/quân đoàn
    (re.compile(r"(?<!trung )(?<!su )(?<!tieu )(?<!lu )(?<!dai )(?<!quan )\bdoan\s*(\d{2,4})\b"), "doan"),
]
# Lực lượng địa phương: "Huyện đội Vĩnh Linh", "Xã đội Tân Hương", "Tỉnh đội Quảng Trị" -> "hd:vinh linh"…
_LOCAL_UNIT = re.compile(r"\b(huyen doi|xa doi|tinh doi)\s+((?:[a-z]+\s?){1,3})")
_LOCAL_PREFIX = {"huyen doi": "hd", "xa doi": "xd", "tinh doi": "td"}
# Hòm thư / quân bưu (mật danh đơn vị thay tên thật, hay có trên thư từ, giấy báo tử):
# "HT 810 860 A10 S21 Y27 C41", "Hòm thư: 31440.XB", "KHQS 540676". Mỗi số hòm thư -> "ht810";
# cả chuỗi -> "htx:810-860-a10-s21-y27-c41" (trùng nguyên chuỗi là bằng chứng rất mạnh).
# KHÔNG tự đổi số hòm thư ra tên sư đoàn: chưa có bảng tra đã xác minh nguồn.
_HOM_THU = re.compile(r"\b(?:hom thu|ht|khqs|quan buu|qb)(?:\s+lien lac)?\s*((?:[a-z]{0,2}\d{2,10}[a-z]{0,2}\b\s*){1,8})")


def unit_codes(text: str) -> set[str]:
    """Rút mã đơn vị chuẩn: "Trung đoàn 24" / "E24" -> {"e24"}."""
    n = norm(text)
    codes = set()
    for pattern, prefix in _UNIT_PATTERNS:
        for m in pattern.finditer(n):
            codes.add(prefix + m.group(1))
    for m in _LOCAL_UNIT.finditer(n):
        codes.add(f"{_LOCAL_PREFIX[m.group(1)]}:{m.group(2).strip()}")
    for m in _HOM_THU.finditer(n):
        tokens = m.group(1).split()
        for t in tokens:
            digits = re.sub(r"\D", "", t)
            if re.fullmatch(r"\d{3,10}[a-z]{0,2}", t):
                codes.add("ht" + digits)
        if len(tokens) >= 2:
            codes.add("htx:" + "-".join(tokens))
    # Cả ô chỉ ghi một con số ("559"): trong dữ liệu mộ gần như luôn là Đoàn 559
    if not codes and re.fullmatch(r"\d{3}", n):
        codes.add("doan" + n)
    return codes


def unit_level(code: str) -> str:
    """Cấp của mã đơn vị: "e24" -> "e", "hd:vinh linh" -> "hd"."""
    return code.split(":")[0] if ":" in code else re.sub(r"\d.*$", "", code)


_YEAR = re.compile(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b")


def years_in(text: str) -> list[int]:
    return [int(y) for y in _YEAR.findall(text or "")]


# --- Dữ liệu cá nhân & lừa đảo ---------------------------------------------
_PHONE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_ADDRESS = re.compile(r"(?i)(số nhà|so nha|địa chỉ|dia chi|ngõ|ngo|ngách|hẻm|hem)\s*[:\-]?\s*[^\n,.;]{0,60}")
_BANK = re.compile(r"(?i)\b(stk|số tài khoản|so tai khoan)\b\s*[:\-]?\s*[\d\s.]{6,24}")


def redact_pii(text: str) -> str:
    """Che số điện thoại, email, địa chỉ nhà, số tài khoản trước khi gửi ra ngoài (LLM)."""
    text = _EMAIL.sub("[email]", text or "")
    text = _BANK.sub("[tài khoản]", text)
    text = _PHONE.sub("[số điện thoại]", text)
    text = _ADDRESS.sub(lambda m: m.group(1) + " [đã ẩn]", text)
    return text


SCAM_KEYWORDS = [
    "chuyen khoan", "chuyen tien", "dat coc", "le phi", "phi tim", "phi dich vu",
    "so tai khoan", "stk", "nap tien", "gui tien", "chi phi tim", "tra phi",
    "ngoai cam", "goi hon", "ngoai cảm", "tam linh tim mo", "bao dam tim thay",
    "momo", "the cao",
]


def scam_hits(text: str) -> list[str]:
    n = " " + norm(text) + " "
    return [k for k in SCAM_KEYWORDS if (" " + norm(k) + " ") in n]


def accent_name(text: str) -> str:
    """Họ tên GIỮ DẤU, chữ thường, chuẩn NFC, một khoảng trắng: "Nguyễn  Trí Thức" -> "nguyễn trí thức".
    Dùng để phân biệt tên khác dấu ("Tám"/"Tâm"/"Tam") mà norm_name đã gộp làm một (luật M28)."""
    t = unicodedata.normalize("NFC", (text or "").lower())
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())[:120]


def has_diacritics(text: str) -> bool:
    return any(unicodedata.decomposition(ch) for ch in text if ch.isalpha()) or "đ" in text


def place_area(text: str, cemetery: bool = False) -> list[str]:
    """Các tỉnh CŨ (63 tỉnh) mà một địa danh chỉ tới, chỉ những tỉnh biết tọa độ (luật M29).
    Với tên nghĩa trang, thêm các nghĩa trang nổi tiếng không ghi tên tỉnh ("NTLS Trường Sơn" -> Quảng Trị)."""
    from .places import CEMETERY_PROVINCE_HINTS, OLD_PROVINCE_COORDS
    found = old_province_keys(text)
    if cemetery and not found:
        n = " " + norm(text) + " "
        for hint, provs in CEMETERY_PROVINCE_HINTS.items():
            if " " + hint + " " in n:
                found |= provs
    return sorted(p for p in found if p in OLD_PROVINCE_COORDS)


def unit_area(units) -> set[str]:
    """Địa bàn của đơn vị gắn với vùng: quân khu ("qk4") và tỉnh đội ("td:quang tri"). Sư đoàn chủ lực thì không."""
    from .places import MILITARY_REGION_PROVINCES, OLD_PROVINCE_COORDS
    out: set[str] = set()
    for u in units or ():
        if u in MILITARY_REGION_PROVINCES:
            out |= MILITARY_REGION_PROVINCES[u]
        elif u.startswith("td:"):
            out |= old_province_keys(u[3:])
    return {p for p in out if p in OLD_PROVINCE_COORDS}
