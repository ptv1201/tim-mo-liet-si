"""Trích xuất thông tin liệt sĩ từ văn bản.

Tầng 1 (miễn phí): luật + regex + từ điển địa danh.
Tầng 2 (tùy chọn): DeepSeek, chỉ gọi khi văn bản tự do có dấu hiệu liên quan
mà luật chưa trích đủ. Văn bản luôn được che dữ liệu cá nhân trước khi gửi.
"""
import hashlib
import json
import logging
import re

from . import llm
from .normalize import norm, norm_name, province_keys, redact_pii, split_aliases, unit_codes, years_in

log = logging.getLogger(__name__)

RULE_VERSION = "rules-v6"
LLM_VERSION = "llm-v1"

# Từ khóa cho thấy văn bản có thông tin hữu ích cho việc tìm mộ
_RELEVANT = [
    "liet si", "hy sinh", "nghia trang", "mo ", "bia", "que", "don vi", "trung doan",
    "su doan", "tieu doan", "nhap ngu", "sinh nam", "an tang", "hai cot", "quy tap",
]
# Bình luận xã giao không cần xử lý
_SMALL_TALK = re.compile(
    r"^(cam on|xin chia buon|chia buon|thanh kinh phan uu|kinh vieng|vinh biet|"
    r"cau mong|mong som|chuc gia dinh|up|len|hong|theo doi|\.+)\b.{0,40}$"
)

_NAME_AFTER = re.compile(
    r"(?:liet si|ls|ten la|ho ten|bac|chu|ong)\s*[:\-]?\s*"
    r"([A-ZĐÀ-Ỹ][a-zà-ỹđ]+(?:[ \t]+[A-ZĐÀ-Ỹ][a-zà-ỹđ]+){1,4})"  # không vượt qua dòng mới
)
_CEMETERY = re.compile(r"(?i)(nghĩa trang[^\n,.;]{2,80})")
_YEAR4 = r"((?:18[89]|19\d|20[0-2])\d)\b"  # chỉ năm hợp lý 1880-2029
# Nhận cả chữ gõ không dấu ("sinh nam 1950", "que Hai Hau"); "hy sinh năm 1972" KHÔNG phải năm sinh
_BIRTH = re.compile(r"(?<!hy )(?<!hi )(?:\bsinh|\bsn|năm sinh|nam sinh)\s*(?:năm|nam)?\s*[:\-]?\s*(?:\d{1,2}[/\-.]){0,2}"
                    + _YEAR4, re.I)
_DEATH = re.compile(r"(?:hy sinh|hi sinh|mất|tử trận|tu tran)[^\d\n]{0,25}(?:\d{1,2}[/\-.]){0,2}" + _YEAR4, re.I)
# Quê quán: dừng ở cụm "hy sinh/nhập ngũ/sinh năm…" để không ôm cả câu sau
_HOMETOWN = re.compile(r"(?i)\b(?:quê|que)(?:\s*(?:quán|quan))?\b\s*[:\-]?\s*([^\n.;]{3,120}?)"
                       r"(?=\s*,?\s*(?:hy sinh|hi sinh|nhập ngũ|nhap ngu|sinh năm|sinh nam|đơn vị|don vi)|[\n.;]|$)")


def content_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def is_relevant(text: str) -> bool:
    n = norm(text)
    if len(n) < 12 or _SMALL_TALK.match(n):
        return False
    padded = " " + n + " "
    return any(k in padded for k in _RELEVANT) or bool(years_in(text)) or bool(unit_codes(text))


# Họ Việt Nam phổ biến (đã bỏ dấu) – dùng để loại các cụm viết hoa không phải tên người
# như "Tỉnh Kon Tum", "Hồng Đức", "Gia Đình"…
VN_SURNAMES = set("""
nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly dinh luong trinh dao mai cao lam ha ta chu
to doan vuong truong luu kieu thai quach lai tang trieu dam kim chau hua nong lo luc mac phung khong tu be dong doan
nghiem giang tong vien duong than au diep ong trinh la la bach cu dieu han hau khuc lang lieu man ninh quan sam tieu
tong ung vi thach lu phi khuat nham
""".split())  # bỏ các họ hiếm dễ nhầm với chữ thường gặp: Hồng, Hoa, Văn, Công, Phương…
# Cụm từ cho thấy đây là địa danh/đơn vị chứ không phải tên người
_NOT_NAME_PHRASES = ("nghia trang", "mat tran", "su doan", "trung doan", "tieu doan", "dai doi", "gia dinh",
                     "quan khu", "quan doan", "liet si", "tinh ", "huyen ", "thon ", "xa ", "thanh pho")


def plausible_name(name: str) -> bool:
    parts = (name or "").split()
    if not 2 <= len(parts) <= 5 or not all(p[:1].isupper() for p in parts):
        return False
    n = norm(name).split()
    if n[0] not in VN_SURNAMES:
        return False
    padded = " " + " ".join(n) + " "
    return not any(" " + p in padded for p in _NOT_NAME_PHRASES)


# Người đăng thường không viết "liệt sĩ X" mà kể theo quan hệ họ hàng: "tìm mộ ông nội tôi là Nguyễn Văn A",
# "chú ruột cháu tên Lê Văn B", "ông cháu Trần Văn C", "bố tôi: Phạm Văn D", có khi gõ toàn chữ thường.
_KIN_NAME = re.compile(
    r"(?<![a-zà-ỹđ])(?:liệt sĩ|liệt sỹ|liet si|ls|mộ|mo|ông|ong|bà|bác|bac|chú|chu|cậu|cau|dượng|anh|em|bố|bo|cha|ba)(?![a-zà-ỹđ])"
    r"(?:\s+(?:nội|noi|ngoại|ngoai|ruột|ruot|trai|họ|ho|cả|ca|út|ut|lớn|lon|thứ\s+\w+))*"
    r"(?:\s+(?:của\s+|cua\s+)?(?:tôi|toi|cháu|chau|em|con|mình|minh|chúng tôi|chung toi|chúng cháu|nhà tôi|"
    r"nha toi|gia đình tôi|gia dinh toi))?"
    r"(?:\s+(?:có tên là|co ten la|tên là|ten la|tên|ten|họ tên|ho ten|là|la))?\s*[:\-]?\s*"
    r"([a-zà-ỹđ]+(?:[ \t]+[a-zà-ỹđ]+){1,5})", re.I)
# Chữ đứng ngay sau tên trong câu kể: gặp là dừng (VD "Nguyễn Văn An sinh năm 1950"). So khớp NGUYÊN DẤU, vì bỏ dấu
# thì "tại" trùng tên "Tài", "hài" trùng "Hải", "có" trùng "Cờ". Chỉ thêm dạng không dấu khi không trùng tên người.
_AFTER_NAME = set("""sinh quê que hy hi nhập nhap năm ở tại thuộc thuoc đơn liệt liet mất là của cua và tôi toi cháu
chau đã được duoc hiện nay người nguoi đi bộ đội trong vào khi lúc ra mộ nghĩa nghia hài xã huyện huyen tỉnh
tinh thôn có không khong""".split())
_AFTER_NAME |= {"tên", "mến", "lâu", "chia", "sẻ", "kính", "trợ"}
_KIN_MODIFIERS = {"nội", "ngoại", "ruột", "trai", "út"}
# Họ viết CÓ DẤU: so nguyên dấu để "đang" không thành họ Đặng, "trân" thành Trần, "quản" thành Quan, "hổ" thành Hồ
_SURNAMES_VI = set("""nguyễn trần lê phạm hoàng huỳnh phan vũ võ đặng bùi đỗ hồ ngô dương lý đinh lương trịnh đào mai
cao lâm hà tạ chu tô đoàn vương trương lưu kiều thái quách lại tăng triệu đàm kim châu hứa nông lò lục mạc phùng khổng
từ bế đồng nghiêm giang tống viên thân âu diệp ông la lã bạch cù điêu hàn hầu khúc lăng liêu mẫn ninh quan sầm tiêu
ưng vi thạch lữ lư phí khuất nhâm""".split())
_CONTACT_BEFORE = re.compile(r"(lien he|lh|sdt|so dien thoai|zalo|goi)\W*$")
_KIN_LOWER = {"ông", "bà", "bác", "chú", "cậu", "dượng", "anh", "em", "bố", "cha", "con"}  # viết thường = xưng hô


def _kin_name(text: str) -> str:
    """Tên liệt sĩ đứng sau từ chỉ quan hệ họ hàng; chấp nhận cả chữ thường (trả về dạng Viết Hoa Đầu Chữ)."""
    text = re.sub(r"(?i)\bhuy sinh\b", "hy sinh", text)  # lỗi gõ hay gặp: "Đỗ Hữu Thơm huy sinh 1972"
    pos = 0
    while m := _KIN_NAME.search(text, pos):
        pos = m.start() + 1  # thử chồng lấn: "ông chú tôi Lê Văn B" -> bỏ "ông", thử tiếp từ "chú"
        if _CONTACT_BEFORE.search(norm(text[max(0, m.start() - 25):m.start()])):
            continue  # "liên hệ: anh Phạm Văn X" là người cần liên hệ, không phải liệt sĩ
        words = []
        for w in m.group(1).split():
            if w.lower() in _AFTER_NAME:
                break
            words.append(w)
        if not 2 <= len(words) <= 4 or norm(words[0]) not in VN_SURNAMES:
            continue
        if norm(words[0]) != words[0].lower() and words[0].lower() not in _SURNAMES_VI:
            continue  # chữ có dấu nhưng không đúng dấu của họ nào
        # "ông nội", "Ông ngoại": "Ông" cũng là họ, nhưng đây là từ xưng hô chứ không phải tên
        if any(w.lower() in _KIN_MODIFIERS or w in _KIN_LOWER for w in words):
            continue
        name = " ".join(w[:1].upper() + w[1:].lower() for w in words)
        if plausible_name(name):
            return name
    return ""


def rule_extract(text: str) -> dict:
    """Trích thông tin bằng luật. Trả về dict entities (có thể rỗng)."""
    ent: dict = {}
    if not text:
        return ent
    # Tên: tìm sau các tiền tố "liệt sĩ", "bác", "chú"…, trên văn bản gốc (cần chữ hoa)
    accentless_prefix = re.sub(r"(?i)liệt sĩ|liệt sỹ", "liet si", text)
    accentless_prefix = re.sub(r"(?i)\btên là\b", "ten la", accentless_prefix)
    accentless_prefix = re.sub(r"(?i)\bhọ tên\b", "ho ten", accentless_prefix)
    accentless_prefix = re.sub(r"\bBác\b|\bbác\b", "bac", accentless_prefix)
    accentless_prefix = re.sub(r"\bChú\b|\bchú\b", "chu", accentless_prefix)
    accentless_prefix = re.sub(r"\bÔng\b|\bông\b", "ong", accentless_prefix)
    # Thử mọi cụm tên tìm được, lấy cụm đầu tiên trông giống họ tên người thật
    for m in _NAME_AFTER.finditer(accentless_prefix):
        # "Nghĩa trang liệt sĩ Trường Sơn": cụm sau "liệt sĩ" là tên nghĩa trang, không phải tên người
        if norm(accentless_prefix[max(0, m.start() - 14):m.start()]).endswith("nghia trang"):
            continue
        if plausible_name(m.group(1)):
            ent["name"] = m.group(1).strip()
            break
    if "name" not in ent and (kin := _kin_name(text)):
        ent["name"] = kin

    if m := _BIRTH.search(text):
        ent["birth_year"] = int(m.group(1))
    if m := _DEATH.search(text):
        ent["death_year"] = int(m.group(1))
    if m := _HOMETOWN.search(text):
        ent["hometown"] = m.group(1).strip()
    if m := _CEMETERY.search(text):
        ent["cemetery"] = m.group(1).strip()
    units = unit_codes(text)
    if units:
        ent["units"] = sorted(units)
    provinces = province_keys(text)
    if provinces:
        ent["provinces"] = sorted(provinces)
    return ent


def _needs_llm(text: str, ent: dict) -> bool:
    if not llm.enabled() or not is_relevant(text):
        return False
    core = sum(1 for k in ("name", "hometown", "units", "birth_year", "death_year", "cemetery") if ent.get(k))
    return len(norm(text)) > 60 and core < 3


EXTRACT_SYSTEM_PROMPT = """Bạn là công cụ trích xuất thông tin liệt sĩ từ bài viết tiếng Việt về tìm mộ.
Chỉ trả về MỘT đối tượng JSON, không giải thích. Trường nào không có trong văn bản thì để null, KHÔNG đoán.
Schema:
{"name": string|null, "aliases": [string], "birth_year": int|null, "death_year": int|null,
 "hometown": string|null, "unit": string|null, "father_name": string|null, "mother_name": string|null,
 "cemetery": string|null, "grave_location": string|null, "death_place": string|null,
 "relevant": bool}
"relevant" = false nếu văn bản không chứa thông tin giúp xác định liệt sĩ hoặc mộ (ví dụ lời chia buồn, cảm ơn).
"name" là họ tên LIỆT SĨ, kể cả khi người viết gọi theo quan hệ họ hàng ("ông nội tôi là…", "chú cháu tên…",
"bác cả của tôi:…"); không lấy tên người đăng hay người cần liên hệ. Viết hoa chữ cái đầu mỗi chữ."""


def llm_extract(text: str) -> dict | None:
    data = llm.chat_json(EXTRACT_SYSTEM_PROMPT, redact_pii(text)[:6000])
    if not isinstance(data, dict):
        return None
    out: dict = {"relevant": bool(data.get("relevant", True))}
    for k in ("name", "hometown", "unit", "father_name", "mother_name", "cemetery", "grave_location", "death_place"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()[:200]
    for k in ("birth_year", "death_year"):
        v = data.get(k)
        if isinstance(v, int) and 1880 <= v <= 2030:
            out[k] = v
    aliases = data.get("aliases")
    if isinstance(aliases, list):
        out["aliases"] = [a.strip()[:80] for a in aliases if isinstance(a, str) and a.strip()][:5]
    if out.get("unit"):
        out["units"] = sorted(unit_codes(out["unit"]))
    if out.get("hometown"):
        out["provinces"] = sorted(province_keys(out["hometown"]))
    return out


def extract_text(text: str, allow_llm: bool = True) -> tuple[dict, bool, bool]:
    """Trả về (entities, used_llm, relevant). allow_llm=False: chỉ dùng luật (không tốn phí)."""
    if not is_relevant(text):
        return {}, False, False
    ent = rule_extract(text)
    if allow_llm and _needs_llm(text, ent):
        try:
            got = llm_extract(text)
        except Exception:  # LLM lỗi không được làm hỏng pipeline
            log.exception("LLM extract failed")
            got = None
        if got is not None:
            relevant = got.pop("relevant", True)
            # Luật ưu tiên cho các trường đã có; LLM bổ sung chỗ trống
            merged = {**got, **{k: v for k, v in ent.items() if v}}
            return merged, True, relevant
    return ent, False, True


def current_version() -> str:
    return f"{RULE_VERSION}+{LLM_VERSION if llm.enabled() else 'nollm'}"


def stable_json_hash(obj) -> str:
    return content_hash(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str))


__all__ = [
    "content_hash", "extract_text", "rule_extract", "current_version", "stable_json_hash",
    "norm_name", "split_aliases",
]
