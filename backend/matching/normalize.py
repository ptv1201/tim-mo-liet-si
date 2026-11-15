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
]


def unit_codes(text: str) -> set[str]:
    """Rút mã đơn vị chuẩn: "Trung đoàn 24" / "E24" -> {"e24"}."""
    n = norm(text)
    codes = set()
    for pattern, prefix in _UNIT_PATTERNS:
        for m in pattern.finditer(n):
            codes.add(prefix + m.group(1))
    return codes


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
