"""Đọc ảnh đính kèm bài đăng bằng DeepSeek (deepseek-flash đọc được ảnh).

Mỗi ảnh được hỏi: đây là loại giấy tờ gì, có đọc được không, có thông tin liệt sĩ hữu ích không.
- Ảnh mờ, ảnh phong cảnh, ảnh người, ảnh không có chữ  -> useful=False, BỎ QUA (không dùng tiếp).
- Bài DANH SÁCH (bài cung cấp thông tin, hoặc tiêu đề/mở đầu nói về danh sách / nghĩa trang): mọi liệt sĩ đọc
  được trong ảnh (ảnh danh sách nhiều người, hoặc mỗi ảnh một bia mộ) -> nhập thành bản ghi nguồn
  "Đóng góp cộng đồng – danh sách đọc từ ảnh bài Facebook" (loại cộng đồng, CHƯA XÁC MINH).
- Bài TÌM MỘ: giấy báo tử / lý lịch / bia mộ của người TRÙNG TÊN với bài -> bổ sung các ô còn trống trong hồ sơ
  so khớp của bài. Ảnh có nhiều người khác tên (VD giấy tờ của hai anh em) thì không tự bổ sung để tránh nhầm.
- Người chỉ đọc được một chữ tên, hoặc chỉ có tên mà không có thông tin nào khác -> bỏ (quá mơ hồ).

Mỗi ảnh chỉ đọc một lần (khóa theo mã băm nội dung ảnh + phiên bản lời nhắc), nên chạy lại không tốn thêm tiền.
Chữ đọc được được che số điện thoại / email / số tài khoản trước khi lưu.
Lưu ý dữ liệu cá nhân: ẢNH được gửi nguyên vẹn sang DeepSeek (không che được chữ trong ảnh trước khi gửi).
"""
import hashlib
import logging
import re

from django.utils import timezone

from . import llm
from .models import ImageReading, MartyrRecord, MatchItem
from .normalize import is_nameless, norm, redact_pii

log = logging.getLogger(__name__)
# Phiên bản lời nhắc; đổi lời nhắc theo hướng khác thì tăng để đọc lại (tốn tiền). Lần thêm câu "chỗ mờ để null"
# KHÔNG tăng: kết quả cũ được lọc lại bằng code (_clean_person, lệnh read_post_images --reclean), không cần đọc lại.
VERSION = "img-v1"
LIST_SOURCE = "Đóng góp cộng đồng – danh sách đọc từ ảnh bài Facebook"
MAX_PERSONS = 80
_YEAR = re.compile(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b")

VISION_PROMPT = """Bạn đọc ảnh đính kèm bài đăng tìm mộ liệt sĩ Việt Nam. Chỉ trả về MỘT đối tượng JSON, không giải thích.
Schema:
{"kind": "giay_bao_tu" | "ly_lich" | "bia_mo" | "danh_sach" | "giay_to_khac" | "khong_huu_ich",
 "readable": bool,
 "useful": bool,
 "text": string,
 "persons": [{"name": string, "birth_year": int|null, "death_year": int|null, "hometown": string|null,
              "unit": string|null, "rank": string|null, "death_place": string|null, "cemetery": string|null,
              "grave_location": string|null, "father_name": string|null, "mother_name": string|null}],
 "note": string}
Quy tắc:
- kind: "giay_bao_tu" giấy báo tử; "ly_lich" lý lịch, giấy chứng nhận, bằng Tổ quốc ghi công; "bia_mo" ảnh bia mộ một người;
  "danh_sach" danh sách mộ / liệt sĩ / bảng tên trong nghĩa trang (nhiều người); "giay_to_khac" giấy tờ khác có thông tin
  liệt sĩ; "khong_huu_ich" ảnh người, phong cảnh, ảnh không có chữ, hoặc không liên quan.
- readable=false nếu ảnh quá mờ, quá nhỏ, bị che, không đọc chắc chắn được chữ. Khi đó persons=[] và useful=false.
- useful=true chỉ khi đọc được ít nhất họ tên liệt sĩ kèm một thông tin khác (năm, quê, đơn vị, nơi an táng...).
- text: chép lại NGUYÊN VĂN phần chữ đọc được (tối đa 3000 ký tự), giữ dấu tiếng Việt.
- persons: mỗi liệt sĩ một phần tử, CHỈ ghi điều đọc được rõ trong ảnh, KHÔNG đoán. Trường không có thì null.
  Chỗ nào mờ, bị che, đọc không chắc thì để null, TUYỆT ĐỐI không viết "...", "?", không điền chữ đoán.
  Không đọc trọn được họ tên thì bỏ người đó.
  Năm phải là số 4 chữ số. Không đưa người thân/người khai vào persons (chỉ ghi tên cha/mẹ vào father_name/mother_name).
- note: một câu ngắn mô tả ảnh."""

LIST_HINT = re.compile(r"\b(danh sach|ds liet si)\b")


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _mime(name: str) -> str:
    n = name.lower()
    return "image/png" if n.endswith(".png") else "image/webp" if n.endswith(".webp") else "image/jpeg"


def _year(v):
    if isinstance(v, int) and 1880 <= v <= timezone.now().year:
        return v
    m = _YEAR.search(str(v or ""))
    return int(m.group(1)) if m else None


# Dấu hiệu model "cố đọc" chỗ mờ: chữ bị cắt ("F...", "xã Thạch..., huyện..."), dấu hỏi, ô trống "[?]", "không rõ"
_UNSURE = re.compile(r"\.\.\.|…|\?|\[(?!đã ẩn\])[^\]]*\]|không rõ|khong ro|không đọc được|xxx", re.I)


def _unsure(v) -> bool:
    return bool(_UNSURE.search(str(v or "")))


def _clean_person(p: dict) -> dict | None:
    """Chỉ giữ điều đọc RÕ trong ảnh. Trường có chữ bị cắt / đoán thì bỏ hẳn trường đó (không nhét chữ đoán vào
    dữ liệu); tên không đọc trọn ("Nguyễn ...") thì bỏ cả người."""
    if not isinstance(p, dict):
        return None
    name = " ".join(str(p.get("name") or "").split())[:120]
    if not name or is_nameless(name) or len(name.split()) < 2 or _unsure(name):  # "BÌNH", "Nguyễn ..." -> bỏ
        return None
    if name.isupper():
        name = name.title()  # bia mộ khắc chữ hoa: "NGUYỄN VĂN LỤC" -> "Nguyễn Văn Lục"
    out = {"name": name,
           "birth_year": None if _unsure(p.get("birth_year")) else _year(p.get("birth_year")),
           "death_year": None if _unsure(p.get("death_year")) else _year(p.get("death_year"))}
    for k in ("hometown", "unit", "rank", "death_place", "cemetery", "grave_location", "father_name", "mother_name"):
        v = p.get(k)
        ok = isinstance(v, str) and v.strip() and not _unsure(v)
        out[k] = redact_pii(str(v).strip())[:200] if ok else ""
    if not any(v for k, v in out.items() if k != "name"):
        return None  # chỉ có tên, không có năm/quê/đơn vị/nơi an táng: không đủ để dùng
    return out


def reclean_readings() -> dict:
    """Lọc lại kết quả ĐÃ ĐỌC bằng quy tắc hiện hành (không gọi DeepSeek): bỏ trường đoán, người tên không trọn;
    ảnh không còn ai đủ thông tin thì thành "không hữu ích". Sau đó đồng bộ bản ghi danh sách."""
    stats = {"readings": 0, "fields_or_people_dropped": 0, "became_not_useful": 0}
    for r in ImageReading.objects.filter(useful=True):
        cleaned = [x for x in (_clean_person(p) for p in r.persons) if x]
        if cleaned == r.persons:
            continue
        stats["readings"] += 1
        stats["fields_or_people_dropped"] += 1
        if cleaned:
            r.persons = cleaned
            r.save(update_fields=["persons", "updated_at"])
        else:
            r.persons, r.useful, r.kind = [], False, ImageReading.Kind.NOT_USEFUL
            r.save(update_fields=["persons", "useful", "kind", "updated_at"])
            stats["became_not_useful"] += 1
    stats.update(sync_list_records())
    return stats


def sync_list_records() -> dict:
    """Nhập lại bản ghi danh sách từ mọi kết quả hữu ích và XÓA bản ghi không còn ứng với người nào đọc được."""
    from community.models import Post
    readings = list(ImageReading.objects.filter(useful=True).select_related("image__post"))
    st = import_lists(readings)
    keep = set()
    for post in Post.objects.filter(pk__in={r.image.post_id for r in readings}):
        keep |= {f"p{post.pk}-i{r.image_id}-{i + 1}" for r, i, _ in list_people(post)}
    # Lọc bằng Python: `exclude(source_ref__in=keep)` vượt giới hạn số tham số của SQLite khi danh sách lớn.
    stale = [pk for pk, ref in MartyrRecord.objects.filter(source=LIST_SOURCE).values_list("pk", "source_ref")
             if ref not in keep]
    st["removed"] = len(stale)
    for i in range(0, len(stale), 500):
        MartyrRecord.objects.filter(pk__in=stale[i:i + 500]).delete()
    return st


def read_image(post_image) -> ImageReading | None:
    """Đọc một ảnh (hoặc trả về kết quả đã đọc nếu ảnh và lời nhắc không đổi). None nếu chưa bật DeepSeek."""
    data = post_image.image.read()
    post_image.image.close()
    h = _hash(data)
    old = ImageReading.objects.filter(image=post_image).first()
    if old and old.content_hash == h and old.version == VERSION:
        return old
    if not llm.enabled():
        return None
    post = post_image.post
    hint = f"Tiêu đề bài: {post.title[:200]}\nLoại bài: {post.get_kind_display()}"
    got = llm.chat_json_image(VISION_PROMPT, hint, data, _mime(post_image.image.name)) or {}
    persons = [x for x in (_clean_person(p) for p in (got.get("persons") or [])[:MAX_PERSONS]) if x]
    readable = bool(got.get("readable"))
    kind = got.get("kind") if got.get("kind") in ImageReading.Kind.values else ImageReading.Kind.NOT_USEFUL
    useful = bool(got.get("useful")) and readable and bool(persons)
    reading, _ = ImageReading.objects.update_or_create(image=post_image, defaults={
        "content_hash": h, "version": VERSION, "kind": kind if useful else ImageReading.Kind.NOT_USEFUL,
        "readable": readable, "useful": useful, "text": redact_pii(str(got.get("text") or ""))[:4000] if readable else "",
        "persons": persons if useful else [], "note": str(got.get("note") or "")[:300],
    })
    return reading


def is_list_post(post) -> bool:
    """Bài CUNG CẤP thông tin (ảnh bia mộ, danh sách nghĩa trang…), hoặc bài có tiêu đề ghi rõ "danh sách".

    Bài tìm mộ thường nhắc "mộ liệt sĩ", "nghĩa trang" trong tiêu đề nhưng ảnh là giấy tờ của MỘT người được tìm,
    nên không coi là danh sách.
    """
    return post.kind == "providing" or bool(LIST_HINT.search(norm(post.title)))


MIN_LIST_PEOPLE = 3  # ảnh trong một bài có từ 3 liệt sĩ khác nhau trở lên thì coi là bài danh sách


def _is_post_person(post, name: str) -> bool:
    """Người này có phải liệt sĩ mà bài đang tìm không (trùng ô họ tên, hoặc tên có trong tiêu đề/mô tả)."""
    from .normalize import norm_name
    n = norm_name(name)
    if post.martyr_name and norm_name(post.martyr_name) == n:
        return True
    return (" " + n + " ") in (" " + norm(post.title + " " + (post.body or "")) + " ")


def list_people(post, readings=None) -> list[tuple]:
    """Những người trong ảnh của bài được nhập thành bản ghi danh sách: [(reading, chỉ số, person)].

    - Bài danh sách theo tiêu đề / bài cung cấp: mọi người đọc được.
    - Bài bị xếp nhầm là "tìm mộ" (VD "GỬI VỀ QUÊ HƯƠNG NINH BÌNH", "NTLS VĨNH LINH PHẦN 1" kèm ảnh nhiều bia mộ):
      nếu ảnh của chính bài đó có >= 3 liệt sĩ khác nhau thì cũng là danh sách, nhưng BỎ người trùng với liệt sĩ
      mà bài đang tìm (giấy tờ của chính người được tìm không phải "mộ đã tìm thấy").
    """
    from .normalize import norm_name
    if readings is None:
        readings = list(ImageReading.objects.filter(image__post=post, useful=True))
    readings = [r for r in readings if r.useful and r.image.post_id == post.pk]
    items = [(r, i, p) for r in readings for i, p in enumerate(r.persons)]
    # Bài có cả file danh sách: người đã nạp từ file (gõ sẵn, đủ cột hơn) thì không nhập lại từ ảnh (luật D13)
    from .attachments import file_names_for_post
    in_file = file_names_for_post(post.pk)
    if in_file:
        items = [(r, i, p) for r, i, p in items if norm_name(p["name"]) not in in_file]
    if is_list_post(post):
        return items
    grave_kinds = (ImageReading.Kind.GRAVE, ImageReading.Kind.LIST)  # bằng chứng mộ / nghĩa trang
    names = {norm_name(p["name"]) for r in ImageReading.objects.filter(image__post=post, useful=True,
                                                                         kind__in=grave_kinds) for p in r.persons}
    if len(names) < MIN_LIST_PEOPLE:
        return []
    # Giấy báo tử / lý lịch trong bài tìm mộ là của người ĐANG ĐƯỢC TÌM, không phải mộ đã thấy: không nhập
    return [(r, i, p) for r, i, p in items if r.kind in grave_kinds and not _is_post_person(post, p["name"])]


def image_entities(post) -> dict:
    """Thông tin từ ảnh giấy tờ của liệt sĩ mà BÀI TÌM MỘ nói tới, để bổ sung ô còn trống của hồ sơ so khớp.

    Chọn người trùng tên với bài (họ tên trong form, hoặc tên xuất hiện trong tiêu đề/mô tả). Bài không ghi tên thì
    chỉ dùng khi mọi ảnh cùng nói về MỘT người. Bài danh sách (nhiều liệt sĩ) không dùng hàm này.
    """
    if is_list_post(post):
        return {}
    from .normalize import norm_name
    people = [p for r in ImageReading.objects.filter(image__post=post, useful=True)
              .exclude(kind=ImageReading.Kind.LIST) for p in r.persons]
    if not people:
        return {}
    wanted = norm_name(post.martyr_name) if post.martyr_name else ""
    text = " " + norm(post.title + " " + (post.body or "")) + " "
    matches = [p for p in people if (wanted and norm_name(p["name"]) == wanted)
               or (not wanted and " " + norm_name(p["name"]) + " " in text)]
    if not matches:
        names = {norm_name(p["name"]) for p in people}
        if wanted or len(names) != 1:
            return {}  # giấy tờ của người khác hoặc nhiều người: không tự bổ sung
        matches = people
    # Gộp các ảnh cùng một người: chỉ lấy trường mà mọi ảnh có ghi đều THỐNG NHẤT. Hai giấy tờ ghi khác nhau
    # (VD năm hy sinh 1966 và 1979) thì bỏ trường đó, để người duyệt tự xem ảnh gốc.
    p = {}
    for k in matches[0]:
        vals = {norm(str(m[k])) for m in matches if m.get(k)}
        p[k] = next(m[k] for m in matches if m.get(k)) if len(vals) == 1 else ""
    return {k: v for k, v in {
        "name": p["name"], "birth_year": p["birth_year"], "death_year": p["death_year"], "hometown": p["hometown"],
        "unit": p["unit"], "cemetery": p["cemetery"], "father_name": p["father_name"], "mother_name": p["mother_name"],
    }.items() if v}


def import_lists(readings: list[ImageReading], log_fn=lambda m: None) -> dict:
    """Nhập người trong các ảnh DANH SÁCH thành bản ghi nguồn cộng đồng (tăng dần, chạy lại không nhân đôi)."""
    from .importing import RecordSync, row_hash
    sync = RecordSync(LIST_SOURCE, ["full_name", "birth_year", "death_year", "hometown", "unit", "rank", "death_place",
                                    "cemetery", "grave_location", "father_name", "mother_name", "raw", "source_url",
                                    "provider_name", "collected_at"], match_now=True, log=log_fn)
    per_reading = {}
    by_post = {}
    for r in readings:
        by_post.setdefault(r.image.post_id, (r.image.post, []))[1].append(r)
    for post, rs in by_post.values():
        for r, i, p in list_people(post, rs):
            per_reading[r.pk] = per_reading.get(r.pk, 0) + 1
            raw = {**p, "post_id": post.pk, "image_id": r.image_id, "dong": i + 1}
            rec = MartyrRecord(
                full_name=p["name"], birth_year=p["birth_year"], death_year=p["death_year"], hometown=p["hometown"],
                unit=p["unit"], rank=p["rank"][:80], death_place=p["death_place"],
                cemetery=p["cemetery"] or (post.cemetery or ""), grave_location=p["grave_location"][:120],
                father_name=p["father_name"][:120], mother_name=p["mother_name"][:120],
                source_ref=f"p{post.pk}-i{r.image_id}-{i + 1}", source_url=post.external_url or "",
                source_kind=MartyrRecord.SourceKind.COMMUNITY, provider_name=(post.external_source or "Người dùng")[:120],
                verification=MartyrRecord.Verification.UNVERIFIED,
                verification_note="Máy đọc từ ảnh danh sách trong bài đăng; có thể đọc sai, cần đối chiếu ảnh gốc.",
                raw=raw, collected_at=timezone.now(),
            )
            text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
            years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
            rec.search_text = " " + norm(f"{text} {years}") + " "
            sync.add(rec, row_hash({k: str(v) for k, v in raw.items()}))
    st = sync.finish()
    for pk, n in per_reading.items():
        ImageReading.objects.filter(pk=pk).update(imported_records=n)
    if st.new or st.changed:
        MatchItem.objects.exclude(kind=MatchItem.Kind.RECORD).filter(active=True).update(dirty=True)
    return {"new": st.new, "changed": st.changed, "unchanged": st.unchanged}


def read_posts(limit: int | None = None, post_ids=None, progress=None) -> dict:
    """Đọc các ảnh CHƯA đọc (hoặc đã đổi), bổ sung hồ sơ bài, nhập ảnh danh sách. Trả về thống kê."""
    from community.models import PostImage
    from . import pipeline
    qs = PostImage.objects.select_related("post").order_by("pk")
    if post_ids:
        qs = qs.filter(post_id__in=post_ids)
    done_ids = set(ImageReading.objects.filter(version=VERSION).values_list("image_id", flat=True))
    todo = [im for im in qs if im.pk not in done_ids][: limit or None]
    stats = {"read": 0, "useful": 0, "unreadable": 0, "not_useful": 0, "errors": 0, "kinds": {}}
    readings, touched_posts = [], set()
    for i, im in enumerate(todo, 1):
        try:
            r = read_image(im)
        except Exception as e:  # lỗi mạng / ảnh hỏng: bỏ qua ảnh này, lần sau đọc lại
            log.warning("Không đọc được ảnh %s: %s", im.pk, e)
            stats["errors"] += 1
            continue
        if r is None:
            break  # chưa bật DeepSeek
        stats["read"] += 1
        stats["kinds"][r.kind] = stats["kinds"].get(r.kind, 0) + 1
        if r.useful:
            stats["useful"] += 1
            readings.append(r)
            touched_posts.add(im.post_id)
        elif not r.readable:
            stats["unreadable"] += 1
        else:
            stats["not_useful"] += 1
        if progress:
            progress(i, len(todo))
    stats["imported"] = import_lists(readings) if readings else {"new": 0, "changed": 0, "unchanged": 0}
    from community.models import Post
    for post in Post.objects.filter(pk__in=touched_posts).select_related("match_item"):
        pipeline.upsert_item_for_post(post)  # bổ sung thông tin từ ảnh vào hồ sơ so khớp của bài
    stats["posts_enriched"] = len(touched_posts)
    return stats
