"""Dựng dữ liệu so sánh hai bên của một cặp khớp, dùng chung cho trang quản trị web và API app."""
from .models import MatchItem, MatchPair
from .places import province_name
from .rules import explain
from .scoring import WEIGHTS, Profile, score

FIELD_LABELS = {
    "name": "Họ tên", "birth_year": "Năm sinh", "death_year": "Năm hy sinh", "province": "Tỉnh",
    "district": "Huyện", "commune": "Xã", "unit": "Đơn vị", "parents": "Cha mẹ", "cemetery": "Nghĩa trang",
    "place": "Nơi hy sinh / địa bàn đơn vị ↔ nghĩa trang",
}


def side(item: MatchItem, with_private: bool = False) -> dict:
    """Một bên của cặp: giá trị gốc (raw), giá trị chuẩn hóa (norm) và phần mô tả."""
    if item.post_id:
        p = item.post
        raw = {
            "name": f"{p.martyr_name} {('(' + p.aliases + ')') if p.aliases else ''}".strip(),
            "birth_year": p.birth_year, "death_year": p.death_year,
            "province": p.hometown_province, "district": p.hometown_district, "commune": p.hometown_commune,
            "unit": p.unit, "parents": " / ".join(x for x in (p.father_name, p.mother_name) if x),
            "cemetery": p.cemetery or p.known_burial,
            "place": " | ".join(x for x in (f"Hy sinh: {p.death_place}" if p.death_place else "",
                                            f"Nghĩa trang: {p.cemetery or p.known_burial}"
                                            if (p.cemetery or p.known_burial) else "") if x),
        }
        prof = getattr(p.author, "profile", None)
        header = {
            "type": "post", "id": p.pk,
            "label": f"{p.get_kind_display()} – bài #{p.pk}", "title": p.title, "body": p.body,
            "scam": p.scam_flag, "author": getattr(prof, "display_name", p.author.username),
            "provider_role": p.get_poster_role_display(),
            "extra": {"Vị trí mộ": p.grave_location, "Bia ghi": p.inscription, "Nơi hy sinh": p.death_place,
                      "Di vật": p.relics, "Lời kể vị trí chôn cất": p.burial_story},
            "images": [i.image.url for i in p.images.all()],
            "source_url": "",
        }
        if with_private:
            header["contact"] = {"email": p.author.email, "phone": getattr(prof, "phone", ""),
                                 "note": p.contact_info}
    else:
        r = item.record
        raw = {
            "name": f"{r.full_name} {('(' + r.aliases + ')') if r.aliases else ''}".strip(),
            "birth_year": r.birth_year, "death_year": r.death_year, "province": r.hometown,
            "district": "", "commune": "", "unit": r.unit, "parents": "", "cemetery": r.cemetery,
            "place": " | ".join(x for x in (f"Hy sinh: {r.death_place}" if r.death_place else "",
                                            f"Nghĩa trang: {r.cemetery}" if r.cemetery else "") if x),
        }
        header = {
            "type": "record", "id": r.pk,
            "label": f"Bản ghi nguồn – {r.source}", "title": r.full_name, "body": "",
            "scam": False, "author": r.provider_name or r.source, "provider_role": r.provider_role,
            "extra": {"Vị trí mộ": r.grave_location, "Nơi hy sinh": r.death_place, "Lý do hy sinh": r.death_reason,
                      "Cấp bậc": r.rank, "Chức vụ": r.position, "Đơn vị tiếp nhận": r.reporting_org,
                      "Mã trong nguồn": r.source_ref},
            "images": [], "source_url": r.source_url,
        }
        if with_private:
            header["contact"] = {"phone": r.provider_phone, "address": r.provider_address}
    # Trường không có trong form: hiện giá trị hệ thống đã trích từ văn bản
    for key, val in {"birth_year": item.birth_year, "death_year": item.death_year}.items():
        if not raw.get(key) and val:
            raw[key] = f"{val} (trích từ văn bản)"
    norm = {
        "name": ", ".join(item.all_names) + (f" ({item.accent_name})" if item.accent_name else ""),
        "province": ", ".join(province_name(p) for p in sorted(item.province_set)),
        "unit": ", ".join(item.units).upper(), "district": item.district, "commune": item.commune,
        "cemetery": item.cemetery, "parents": ", ".join(item.parents),
        "place": " | ".join(x for x in (
            ("hy sinh: " + ", ".join(item.death_area)) if item.death_area else "",
            ("nghĩa trang: " + ", ".join(item.cemetery_area)) if item.cemetery_area else "") if x),
    }
    return {"raw": raw, "norm": norm, **header}


def compare_rows(pair: MatchPair, a: dict, b: dict) -> list[dict]:
    fields = pair.score_breakdown.get("fields", {})
    rows = []
    for key, label in FIELD_LABELS.items():
        sim = fields.get(key)
        css = "na" if sim is None else "hi" if sim >= 0.85 else "mid" if sim >= 0.5 else "lo"
        rows.append({
            "key": key, "label": label, "weight": WEIGHTS[key], "sim": sim, "css": css,
            "a": a["raw"].get(key), "b": b["raw"].get(key),
            "a_norm": a["norm"].get(key, ""), "b_norm": b["norm"].get(key, ""),
        })
    return rows


def pair_kind(pair: MatchPair) -> str:
    """Loại cặp để người duyệt hiểu cần làm gì."""
    kinds = {pair.item_a.kind, pair.item_b.kind}
    if kinds == {MatchItem.Kind.RECORD}:
        return "duplicate_records"  # nghi trùng giữa hai bản ghi nguồn
    if MatchItem.Kind.SEEKING in kinds and len(kinds) > 1:
        return "seeking_found"  # bài tìm mộ có thể khớp thông tin mộ
    return "related"


def pair_rules(pair: MatchPair) -> list[dict]:
    """Các luật đã quyết định điểm của cặp, kèm nguyên nhân và căn cứ (xem matching/rules.py).

    Cặp chấm trước khi có danh mục luật không lưu mã luật: tính lại từ hồ sơ hiện tại của hai bên.
    """
    ids = pair.score_breakdown.get("rules")
    if ids is None:
        _, bd = score(Profile.from_item(pair.item_a), Profile.from_item(pair.item_b),
                      use_place=not (pair.item_a.record_id and pair.item_b.record_id))
        ids = bd.get("rules", [])
    if pair.item_a.kind == pair.item_b.kind == MatchItem.Kind.RECORD:
        ids = [*ids, "M22"]
    return explain([*ids, "M21"])
