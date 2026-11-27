"""Đăng bài đơn giản bằng MỘT ô văn bản (không theo form).

Người cao tuổi thường không muốn điền 20 ô; họ chỉ chép lại giấy báo tử hoặc kể bằng lời. Hệ thống:
1. đoán loại bài (tìm mộ hay cung cấp thông tin) từ từ khóa;
2. trích họ tên, năm sinh, năm hy sinh, quê, đơn vị, nghĩa trang bằng đúng bộ luật trích xuất của so khớp
   (matching.extract.rule_extract, miễn phí, tức thì; DeepSeek chỉ dùng khi đã bật và văn bản đủ dài);
3. trả về phần "máy hiểu được" để người đăng xem lại trước khi gửi. Bài vẫn qua kiểm duyệt như mọi bài khác.

Văn bản gốc luôn được giữ nguyên trong phần mô tả (body), nên không mất thông tin nếu máy trích sai.
"""
import re

from matching.extract import extract_text, rule_extract
from matching.normalize import norm, redact_pii

from .models import Post

_PROVIDING = ["cung cap", "toi biet mo", "da tim thay mo", "hinh anh mo", "danh sach liet si tai", "gui ve que",
              "dang an tang tai", "chup duoc", "toi chup", "bia mo ghi", "mo cua liet si", "gui ve", "thong tin mo"]
_SEEKING = ["tim mo", "nho", "tim kiem", "gia dinh", "ai biet", "mong", "tim giup", "chua tim thay", "tim hai cot",
            "tim thong tin", "xin thong tin", "than nhan"]
MAX_TEXT = 5000


def guess_kind(text: str) -> tuple[str, dict]:
    n = " " + norm(text) + " "
    p = sum(n.count(" " + k + " ") + n.count(" " + k) for k in _PROVIDING)
    s = sum(n.count(" " + k + " ") for k in _SEEKING)
    kind = Post.Kind.PROVIDING if p > s else Post.Kind.SEEKING
    return kind, {"providing_hits": p, "seeking_hits": s}


_PREFIX = re.compile(r"(?i)^(xã|phường|thị trấn|tt|huyện|quận|thị xã|tx|tỉnh|thành phố|tp)\.?\s+")


def split_hometown(text: str) -> tuple[str, str, str]:
    """"xã Hải Anh, huyện Hải Hậu, Nam Định" -> ("Hải Anh", "Hải Hậu", "Nam Định"), GIỮ dấu để người đọc.

    Phần có tiền tố xã/huyện/tỉnh xếp đúng cấp; phần không tiền tố: cuối cùng là tỉnh, trước đó là huyện, rồi xã.
    """
    found = {"commune": "", "district": "", "province": ""}
    rest = []
    for part in [p.strip() for p in re.split(r"[,;–]", text or "") if p.strip()]:
        n = norm(part)
        clean = _PREFIX.sub("", part).strip()
        if re.match(r"^(xa|phuong|thi tran|tt)\b", n):
            found["commune"] = clean
        elif re.match(r"^(huyen|quan|thi xa|tx)\b", n):
            found["district"] = clean
        elif re.match(r"^(tinh|thanh pho|tp)\b", n):
            found["province"] = clean
        else:
            rest.append(clean)
    for slot in ("province", "district", "commune"):  # phần không ghi cấp: lấy từ cuối lên
        if rest and not found[slot]:
            found[slot] = rest.pop()
    return found["commune"], found["district"], found["province"]


def _title(text: str, ent: dict, kind: str) -> str:
    if ent.get("name"):
        prefix = "Tìm mộ liệt sĩ" if kind == Post.Kind.SEEKING else "Thông tin mộ liệt sĩ"
        return f"{prefix} {ent['name']}"[:200]
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return (first[:80] + ("…" if len(first) > 80 else "")) or "Bài đăng"


def parse(text: str, kind: str | None = None, allow_llm: bool = True) -> dict:
    """Văn bản tự do -> các trường của bài đăng (chưa lưu)."""
    text = (text or "").strip()[:MAX_TEXT]
    guessed, hits = guess_kind(text)
    kind = kind if kind in Post.Kind.values else guessed
    ent, used_llm, relevant = extract_text(text, allow_llm=allow_llm)
    if not ent:  # extract_text bỏ qua văn bản "không liên quan"; vẫn thử luật để gợi ý
        ent = rule_extract(text)
    commune, district, province = split_hometown(ent.get("hometown", ""))
    fields = {
        "kind": kind, "title": _title(text, ent, kind), "body": text,
        "martyr_name": ent.get("name", "")[:120],
        "birth_year": ent.get("birth_year"), "death_year": ent.get("death_year"),
        "hometown_province": province[:100], "hometown_district": district[:100], "hometown_commune": commune[:100],
        "unit": (ent.get("unit") or " ".join(ent.get("units", [])).upper())[:200],
        "father_name": (ent.get("father_name") or "")[:120], "mother_name": (ent.get("mother_name") or "")[:120],
        "cemetery": (ent.get("cemetery") or "")[:200], "grave_location": (ent.get("grave_location") or "")[:120],
        "death_place": (ent.get("death_place") or "")[:200],
    }
    labels = {"martyr_name": "Họ tên", "birth_year": "Năm sinh", "death_year": "Năm hy sinh",
              "hometown_province": "Quê quán", "unit": "Đơn vị", "cemetery": "Nghĩa trang"}
    found = [labels[k] for k in labels if fields.get(k)]
    missing = [labels[k] for k in labels if not fields.get(k)]
    warnings = []
    if redact_pii(text) != text:
        warnings.append("Văn bản có số điện thoại/email/số tài khoản. Bài công khai sẽ hiện nguyên văn: "
                        "nên xóa và ghi vào ô liên hệ riêng tư.")
    if not fields["martyr_name"]:
        warnings.append("Máy chưa nhận ra họ tên liệt sĩ. Nên viết rõ, VD: \"Liệt sĩ Nguyễn Văn An\".")
    return {"fields": fields, "found": found, "missing": missing, "warnings": warnings,
            "kind_guess": {"kind": guessed, **hits}, "used_llm": used_llm, "relevant": relevant}
