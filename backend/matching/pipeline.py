"""Quét định kỳ: trích xuất tăng dần -> dựng hồ sơ so khớp -> tìm ứng viên -> chấm điểm -> lưu cặp.

Nguyên tắc tiết kiệm:
- Mỗi nội dung chỉ trích xuất lại khi content_hash hoặc extractor_version đổi.
- Mỗi cặp chỉ chấm lại khi version của một trong hai bên (hoặc scorer_version) đổi.
- Cặp đã từ chối không đề xuất lại trừ khi điểm tăng đáng kể; cặp đã duyệt/đã gửi giữ nguyên.
- LLM xếp hạng lại chỉ cho cặp sát ngưỡng, một lần cho mỗi phiên bản cặp.
"""
import logging
import re
from datetime import datetime, timezone as dt_tz

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from community.models import Comment, Post

from . import llm
from .extract import content_hash, current_version, extract_text, stable_json_hash
from .models import Extraction, JobState, MartyrRecord, MatchItem, MatchPair, SourceType
from .places import PROVINCE_ALIASES
from .normalize import (
    given_name, is_nameless, norm, norm_name, norm_place, old_province_keys, province_keys, redact_pii, split_aliases,
    unit_codes,
)
from .scoring import Profile, score

log = logging.getLogger(__name__)
EPOCH = datetime(2000, 1, 1, tzinfo=dt_tz.utc)
REJECT_REOPEN_DELTA = 10.0  # điểm phải tăng ít nhất chừng này để mở lại cặp đã từ chối
MAX_SCAN = 500


# ---------------------------------------------------------------------------
# 1. Trích xuất tăng dần
# ---------------------------------------------------------------------------
def _watermark(key: str) -> datetime:
    st = JobState.objects.filter(key=key).first()
    if st and st.value.get("ts"):
        return datetime.fromisoformat(st.value["ts"])
    return EPOCH


def _set_watermark(key: str, ts: datetime):
    JobState.objects.update_or_create(key=key, defaults={"value": {"ts": ts.isoformat()}})


def form_is_sufficient(post) -> bool:
    """Bài đã điền đủ các ô chính của form thì KHÔNG gọi LLM đọc phần mô tả tự do (tiết kiệm phí).
    Đủ = có họ tên + ít nhất 2 trong: năm sinh/năm hy sinh, quê quán, đơn vị, nơi an táng."""
    if not post.martyr_name.strip():
        return False
    others = [
        bool(post.birth_year or post.death_year),
        bool(post.hometown_province or post.hometown_district or post.hometown_commune),
        bool(post.unit),
        bool(post.cemetery or post.known_burial),
    ]
    return sum(others) >= 2


def _extract_one(source_type: str, source_id: int, text: str, version: str,
                 allow_llm: bool = True) -> tuple[Extraction, bool]:
    """Trả về (extraction, changed). Không gọi lại trích xuất nếu nội dung và phiên bản không đổi."""
    h = content_hash(text)
    ex = Extraction.objects.filter(source_type=source_type, source_id=source_id).first()
    if ex and ex.content_hash == h and ex.extractor_version == version:
        return ex, False
    entities, used_llm, relevant = extract_text(text, allow_llm=allow_llm)
    if ex is None:
        ex = Extraction(source_type=source_type, source_id=source_id)
    ex.content_hash, ex.extractor_version = h, version
    ex.entities, ex.used_llm, ex.relevant = entities, used_llm, relevant
    ex.save()
    return ex, True


def sync_extractions(full: bool = False) -> set[int]:
    """Trích xuất nội dung mới/sửa. Trả về tập post_id cần dựng lại hồ sơ."""
    version = current_version()
    started = timezone.now()
    since = EPOCH if full else _watermark("extract")
    touched_posts: set[int] = set()

    extracted_posts = Extraction.objects.filter(source_type=SourceType.POST).values("source_id")
    posts = Post.objects.filter(Q(updated_at__gte=since) | ~Q(pk__in=extracted_posts))
    for post in posts.iterator():
        # Văn bản không đổi thì không trích xuất lại, nhưng trường form có thể đã sửa
        _extract_one(SourceType.POST, post.pk, post.title + "\n" + post.body, version,
                     allow_llm=not form_is_sufficient(post))
        touched_posts.add(post.pk)

    extracted_comments = Extraction.objects.filter(source_type=SourceType.COMMENT).values("source_id")
    comments = Comment.objects.filter(Q(updated_at__gte=since) | ~Q(pk__in=extracted_comments))
    for c in comments.iterator():
        _extract_one(SourceType.COMMENT, c.pk, c.body, version)
        touched_posts.add(c.post_id)  # bình luận mới/sửa/ẩn có thể đổi hồ sơ của bài

    _set_watermark("extract", started)
    return touched_posts


def sync_records(full: bool = False, progress=None) -> int:
    since = EPOCH if full else _watermark("records")
    started = timezone.now()
    n = 0
    qs = MartyrRecord.objects.filter(Q(updated_at__gte=since) | Q(match_item__isnull=True))
    for rec in qs.iterator():
        upsert_item_for_record(rec)
        n += 1
        if progress and n % 500 == 0:
            progress(n)
    _set_watermark("records", started)
    return n


# ---------------------------------------------------------------------------
# 2. Dựng hồ sơ so khớp (MatchItem)
# ---------------------------------------------------------------------------
def parse_hometown(text: str) -> tuple[str, str, str]:
    """Tách "xã A, huyện B, tỉnh C" -> (xã, huyện, tỉnh) đã chuẩn hóa (có thể rỗng)."""
    commune = district = province = ""
    unlabeled = []
    # Tách theo , - – ; / ("Mai Lâm/Đông Anh, Hà Nội")
    for part in re.split(r"[,\-–;/]", text or ""):
        n = norm(part)
        if not n or re.search(r"\d|\b(don vi|hy sinh|sinh nam|nhap ngu)\b", n):
            continue
        if re.match(r"^(xa|phuong|thi tran|tt)\b", n):
            commune = norm_place(n)
        elif re.match(r"^(huyen|quan|thi xa|tx)\b", n):
            district = norm_place(n)
        elif re.match(r"^(tinh|thanh pho|tp)\b", n) or province_keys(n):
            province = n
            # "Thọ Xuân Thanh Hoá" viết liền: phần đứng trước tên tỉnh là huyện
            rest = " " + norm_place(n) + " "
            for alias in sorted(PROVINCE_ALIASES, key=len, reverse=True):
                rest = rest.replace(" " + alias + " ", " ")
            rest = rest.strip()
            if rest and len(rest.split()) <= 4 and rest not in ("tinh", "tp", "thanh pho"):
                unlabeled.append(rest)
        elif len(n.split()) <= 4:
            unlabeled.append(n)
    # "quê Hải Hậu, Nam Định": phần không ghi cấp đứng trước tỉnh thường là huyện
    if unlabeled and not district:
        district = unlabeled.pop()
    if unlabeled and not commune:
        commune = unlabeled.pop()
    return commune, district, province


def _save_item(item: MatchItem, keys: dict):
    for k, v in keys.items():
        setattr(item, k, v)
    new_version = stable_json_hash(keys)
    if item.version != new_version:
        item.version = new_version
        item.dirty = True
    item.save()
    return item


def _keys(name, aliases, birth, death, provinces, district, commune, units, parents, cemetery,
          old_provinces=()) -> dict:
    # Mộ không rõ tên không tham gia so khớp (luật M05); vẫn tìm được qua ô tìm kiếm
    nn = "" if is_nameless(name or "") else norm_name(name or "")
    return {
        "norm_name": nn[:120],
        "given_name": given_name(nn)[:30],
        "aliases": sorted({a for a in aliases if a and a != nn}),
        "birth_year": birth or None,
        "death_year": death or None,
        "province_keys": ("|" + "|".join(sorted(provinces)) + "|") if provinces else "",
        "district": district[:100],
        "commune": commune[:100],
        "units": sorted(units),
        "parents": sorted({norm_name(p) for p in parents if p}),
        "cemetery": norm(cemetery)[:200],
        "old_provinces": sorted(old_provinces),
    }


def upsert_item_for_post(post: Post) -> MatchItem:
    ex = Extraction.objects.filter(source_type=SourceType.POST, source_id=post.pk).first()
    ent = ex.entities if ex else {}
    # Bổ sung từ bình luận: chỉ các trường bài còn trống (đơn vị thì cộng dồn)
    comment_ents = [
        e.entities for e in Extraction.objects.filter(
            source_type=SourceType.COMMENT, relevant=True,
            source_id__in=post.comments.filter(is_hidden=False).values("pk"),
        )
    ]

    def first(*vals):
        return next((v for v in vals if v), None)

    name = first(post.martyr_name, ent.get("name"))
    aliases = split_aliases(post.aliases) + [norm_name(a) for a in ent.get("aliases", [])]
    hometown_text = ", ".join(p for p in (post.hometown_commune, post.hometown_district, post.hometown_province) if p)
    provinces = province_keys(post.hometown_province) or province_keys(hometown_text) or set(ent.get("provinces", []))
    old_provs = old_province_keys(post.hometown_province) or old_province_keys(hometown_text)         or old_province_keys(ent.get("hometown", ""))
    units = unit_codes(post.unit) | set(ent.get("units", []))
    birth = first(post.birth_year, ent.get("birth_year"))
    death = first(post.death_year, ent.get("death_year"))
    cemetery = first(post.cemetery, post.known_burial, ent.get("cemetery")) or ""
    district = norm_place(post.hometown_district)
    commune = norm_place(post.hometown_commune)
    if not (district or commune) and ent.get("hometown"):
        commune, district, _ = parse_hometown(ent["hometown"])

    for ce in comment_ents:
        units |= set(ce.get("units", []))
        birth = birth or ce.get("birth_year")
        death = death or ce.get("death_year")
        cemetery = cemetery or ce.get("cemetery", "")
        if not provinces:
            provinces = set(ce.get("provinces", []))

    # Bổ sung từ ảnh giấy tờ của MỘT người (giấy báo tử, lý lịch, bia mộ) do DeepSeek đọc: chỉ ô còn trống
    from .image_reader import image_entities
    img = image_entities(post)
    if img:
        name = name or img.get("name")
        birth = birth or img.get("birth_year")
        death = death or img.get("death_year")
        cemetery = cemetery or img.get("cemetery", "")
        units |= unit_codes(img.get("unit", ""))
        if not provinces and img.get("hometown"):
            provinces = province_keys(img["hometown"])
            old_provs = old_provs or old_province_keys(img["hometown"])
            if not (district or commune):
                commune, district, _ = parse_hometown(img["hometown"])

    keys = _keys(name, aliases, birth, death, provinces, district, commune, units,
                 [post.father_name, post.mother_name, ent.get("father_name"), ent.get("mother_name"),
                  img.get("father_name"), img.get("mother_name")], cemetery,
                 old_provs)
    item = getattr(post, "match_item", None) or MatchItem(post=post, kind=post.kind)
    item.kind = post.kind
    # Chỉ bài đã được kiểm duyệt mới vào kho so khớp
    active = post.status == Post.Status.ACTIVE and post.review_status == "approved"
    if active and not item.active:
        item.dirty = True  # vừa được duyệt: khóa có thể không đổi nhưng chưa từng được tìm ứng viên
    item.active = active
    return _save_item(item, keys)


def record_item_keys(rec: MartyrRecord) -> dict:
    """Khóa so khớp của một bản ghi nguồn (dùng chung cho pipeline và lệnh nhập theo lô)."""
    commune, district, _ = parse_hometown(rec.hometown)
    return _keys(rec.full_name, split_aliases(rec.aliases), rec.birth_year, rec.death_year,
                 province_keys(rec.hometown), district, commune, unit_codes(rec.unit),
                 [rec.father_name, rec.mother_name], rec.cemetery, old_province_keys(rec.hometown))


def upsert_item_for_record(rec: MartyrRecord) -> MatchItem:
    commune, district, _ = parse_hometown(rec.hometown)
    keys = _keys(rec.full_name, split_aliases(rec.aliases), rec.birth_year, rec.death_year,
                 province_keys(rec.hometown), district, commune, unit_codes(rec.unit),
                 [rec.father_name, rec.mother_name], rec.cemetery,
                 old_province_keys(rec.hometown))
    item = getattr(rec, "match_item", None) or MatchItem(record=rec, kind=MatchItem.Kind.RECORD)
    return _save_item(item, keys)


# ---------------------------------------------------------------------------
# 3. Tìm ứng viên qua chỉ mục (không quét mọi cặp)
# ---------------------------------------------------------------------------
def find_candidates(item: MatchItem, profile: Profile):
    qs = MatchItem.objects.filter(active=True).exclude(pk=item.pk)
    record_qs = None
    if item.kind == MatchItem.Kind.RECORD:
        # Bản ghi nguồn với bản ghi nguồn: chỉ để phát hiện TRÙNG (nhiều người báo cùng một liệt sĩ),
        # nên thu hẹp theo cùng tên + năm hy sinh lệch tối đa 1 năm.
        qs = qs.exclude(kind=MatchItem.Kind.RECORD)
        given_all = {given_name(n) for n in profile.names if n}
        if given_all and profile.death_year:
            record_qs = MatchItem.objects.filter(
                active=True, kind=MatchItem.Kind.RECORD, given_name__in=given_all,
                death_year__range=(profile.death_year - 1, profile.death_year + 1),
            ).exclude(pk=item.pk)
            if item.case_id:
                record_qs = record_qs.exclude(case_id=item.case_id)
    if item.case_id:
        qs = qs.exclude(case_id=item.case_id)

    # Tìm ứng viên theo nhiều kênh, mỗi kênh có giới hạn riêng, để kho lớn (hàng trăm nghìn mộ)
    # không làm "Nguyễn Văn An" chỉ lấy 500 dòng bất kỳ mà bỏ sót người đúng.
    given = {given_name(n) for n in profile.names if n}
    prov_q = Q()
    for p in profile.provinces:
        prov_q |= Q(province_keys__contains=f"|{p}|")
    channels = []
    if profile.names:
        channels.append((Q(norm_name__in=profile.names), 2000))           # trùng nguyên họ tên
    if given:
        g = Q(given_name__in=given)
        if profile.provinces:
            channels.append((g & prov_q, MAX_SCAN))                       # cùng tên + cùng tỉnh
        for y, field in ((profile.death_year, "death_year"), (profile.birth_year, "birth_year")):
            if y:
                channels.append((g & Q(**{f"{field}__range": (y - 2, y + 2)}), MAX_SCAN))  # cùng tên + năm gần
        channels.append((g, 200))                                         # dự phòng: chỉ cùng tên
    if profile.provinces and profile.birth_year:
        channels.append((prov_q & Q(birth_year__range=(profile.birth_year - 2, profile.birth_year + 2)), MAX_SCAN))
    ids = set()
    for q, cap in channels:
        ids |= set(qs.filter(q).values_list("pk", flat=True)[:cap])
    if record_qs is not None:
        ids |= set(record_qs.values_list("pk", flat=True)[:MAX_SCAN])

    if settings.IS_POSTGRES and profile.names:
        from django.contrib.postgres.search import TrigramSimilarity
        for n in profile.names[:3]:
            ids |= set(
                qs.annotate(sim=TrigramSimilarity("norm_name", n)).filter(sim__gt=0.35)
                .order_by("-sim").values_list("pk", flat=True)[:100]
            )
    return MatchItem.objects.filter(pk__in=ids).select_related("case", "record")


def profile_for(item: MatchItem, cache: dict) -> Profile:
    """Hồ sơ của item; nếu item thuộc case thì dùng hồ sơ gộp của cả case."""
    if not item.case_id:
        return Profile.from_item(item)
    if item.case_id not in cache:
        prof = Profile()
        for member in MatchItem.objects.filter(case_id=item.case_id):
            prof = prof.merged(Profile.from_item(member))
        cache[item.case_id] = prof
    return cache[item.case_id]


# ---------------------------------------------------------------------------
# 4. Chấm điểm và lưu cặp theo quy tắc dùng lại
# ---------------------------------------------------------------------------
def upsert_pair(a: MatchItem, b: MatchItem, s: float, breakdown: dict, threshold: float) -> MatchPair | None:
    if a.pk > b.pk:
        a, b = b, a
    scorer_version = settings.MATCHING["SCORER_VERSION"]
    pair = MatchPair.objects.filter(item_a=a, item_b=b).first()
    if pair is None:
        if s < settings.MATCHING["NIGHTLY_THRESHOLD"] - 20:
            return None  # quá thấp, không cần lưu
        return MatchPair.objects.create(
            item_a=a, item_b=b, version_a=a.version, version_b=b.version, scorer_version=scorer_version,
            score=s, score_breakdown=breakdown,
            status=MatchPair.Status.PENDING if s >= threshold else MatchPair.Status.AUTO_LOW,
        )
    unchanged = pair.version_a == a.version and pair.version_b == b.version and pair.scorer_version == scorer_version
    if unchanged and not (pair.status == MatchPair.Status.AUTO_LOW and s >= threshold):
        return pair  # đã tính, không làm lại
    if pair.status in (MatchPair.Status.APPROVED, MatchPair.Status.NOTIFIED):
        return pair  # quyết định của người duyệt là cuối cùng
    old = pair.score
    pair.version_a, pair.version_b, pair.scorer_version = a.version, b.version, scorer_version
    pair.score, pair.score_breakdown = s, breakdown
    if not unchanged:
        pair.llm_verdict, pair.llm_reason = "", ""
    if pair.status == MatchPair.Status.REJECTED:
        if s >= threshold and s >= old + REJECT_REOPEN_DELTA:
            pair.status = MatchPair.Status.PENDING
            pair.review_note = (pair.review_note + f"\n[Tự mở lại: điểm {old:.0f} → {s:.0f}]").strip()
    else:
        pair.status = MatchPair.Status.PENDING if s >= threshold else MatchPair.Status.AUTO_LOW
    pair.save()
    return pair


def process_dirty(threshold: float | None = None, only_dirty: bool = True, progress=None) -> dict:
    """only_dirty=False (quét kỹ): quét lại mọi BÀI ĐĂNG/BÌNH LUẬN còn mở; bản ghi nguồn (~600.000 mộ) chỉ quét
    khi vừa thêm/đổi, vì bài đăng đã tự tìm tới chúng. progress(n) được gọi định kỳ (báo tiến độ, kiểm tra lệnh dừng)."""
    threshold = threshold if threshold is not None else settings.MATCHING["PENDING_THRESHOLD"]
    stats = {"items": 0, "pairs": 0, "pending": 0}
    qs = MatchItem.objects.filter(active=True)
    if only_dirty:
        qs = qs.filter(dirty=True)
    else:
        qs = qs.filter(Q(dirty=True) | ~Q(kind=MatchItem.Kind.RECORD))
    case_cache: dict = {}
    for item in qs.select_related("case", "record").iterator():
        stats["items"] += 1
        if progress and stats["items"] % 50 == 0:
            progress(stats["items"])
        prof = profile_for(item, case_cache)
        if prof.names:
            for cand in find_candidates(item, prof):
                s, breakdown = score(prof, profile_for(cand, case_cache))
                if item.kind == cand.kind == MatchItem.Kind.RECORD:
                    # Nghi trùng giữa hai bản ghi nguồn (nhiều người báo cùng một liệt sĩ): chỉ đưa lên khi
                    # rất giống VÀ có quê quán trùng; trùng mỗi tên + năm hy sinh thì quá dễ nhầm người.
                    dup_threshold = settings.MATCHING["DUPLICATE_THRESHOLD"]
                    f = breakdown.get("fields", {})
                    same_place = f.get("province") == 1.0 or (f.get("district") or 0) >= 0.85
                    # Tên chỉ một chữ ("Đ/c Thanh") do hai người khác nhau báo: quá mơ hồ để coi là trùng
                    one_word = min(len(item.norm_name.split()), len(cand.norm_name.split())) < 2
                    if one_word and item.record.provider_name != cand.record.provider_name:
                        same_place = False
                    # Gộp bản ghi cần họ tên gần như giống hệt: "Nguyễn Văn Sơn" ≠ "Nguyễn Như Sơn",
                    # "Nguyễn Văn Dũng" ≠ "Lý Văn Dũng" dù cùng quê, cùng năm
                    same_name = (f.get("name") or 0) >= 0.95
                    # Cả hai đều ghi huyện mà khác nhau (Thọ Xuân vs Hoằng Hóa) thì không phải một người
                    district_conflict = f.get("district") is not None and f["district"] < 0.6
                    if not same_place or not same_name or district_conflict:
                        s = min(s, dup_threshold - 1)
                    breakdown["duplicate_check"] = True
                    if s < dup_threshold and not MatchPair.objects.filter(
                            item_a_id=min(item.pk, cand.pk), item_b_id=max(item.pk, cand.pk)).exists():
                        continue
                    pair = upsert_pair(item, cand, s, breakdown, dup_threshold)
                    stats["pairs"] += 1
                    stats["pending"] += pair is not None and pair.status == MatchPair.Status.PENDING
                    continue
                pair = upsert_pair(item, cand, s, breakdown, threshold)
                if pair:
                    stats["pairs"] += 1
                    stats["pending"] += pair.status == MatchPair.Status.PENDING
        MatchItem.objects.filter(pk=item.pk, version=item.version).update(dirty=False)
    return stats


# ---------------------------------------------------------------------------
# 5. LLM xếp hạng lại các cặp sát ngưỡng (tùy chọn)
# ---------------------------------------------------------------------------
RERANK_SYSTEM_PROMPT = """Bạn hỗ trợ người kiểm duyệt đánh giá hai hồ sơ có phải cùng một liệt sĩ không.
Lưu ý: tên có thể khác dấu/viết tắt, tỉnh có thể đổi tên do sáp nhập, năm có thể lệch 1-2 năm.
Chỉ trả về JSON: {"verdict": "likely" | "unsure" | "unlikely", "reason": "<tối đa 2 câu tiếng Việt>"}"""


def _describe(item: MatchItem) -> str:
    src = item.post or item.record
    base = {
        "tên": item.norm_name, "tên khác": item.aliases, "năm sinh": item.birth_year,
        "năm hy sinh": item.death_year, "tỉnh": sorted(item.province_set), "huyện": item.district,
        "xã": item.commune, "đơn vị": item.units, "cha mẹ": item.parents, "nghĩa trang": item.cemetery,
    }
    text = ""
    if item.post_id:
        text = redact_pii(f"{src.title}\n{src.body}")[:1200]
    return f"{base}\n{text}"


def rerank_pending(limit: int = 50) -> int:
    if not llm.enabled():
        return 0
    lo, hi = settings.MATCHING["LLM_RERANK_BAND"]
    pairs = MatchPair.objects.filter(
        status=MatchPair.Status.PENDING, llm_verdict="", score__gte=lo, score__lte=hi
    ).select_related("item_a__post", "item_a__record", "item_b__post", "item_b__record")[:limit]
    n = 0
    for pair in pairs:
        try:
            data = llm.chat_json(RERANK_SYSTEM_PROMPT, f"HỒ SƠ A:\n{_describe(pair.item_a)}\n\nHỒ SƠ B:\n{_describe(pair.item_b)}",
                                 purpose="rerank")
        except Exception:
            log.exception("LLM rerank failed for pair %s", pair.pk)
            continue
        if isinstance(data, dict) and data.get("verdict") in MatchPair.Verdict.values:
            pair.llm_verdict = data["verdict"]
            pair.llm_reason = str(data.get("reason", ""))[:500]
            pair.save(update_fields=["llm_verdict", "llm_reason", "updated_at"])
            n += 1
    return n


# ---------------------------------------------------------------------------
def run(nightly: bool = False, full: bool = False, progress=None) -> dict:
    """full=True: dựng lại hồ sơ của mọi bài/bản ghi (sau khi đổi cách chuẩn hóa). Cặp không đổi vẫn được dùng lại.
    progress(stage, n): gọi định kỳ để báo tiến độ; có thể ném ngoại lệ để dừng giữa chừng."""
    def step(stage):
        return (lambda n: progress(stage, n)) if progress else None
    touched = sync_extractions(full=full)
    for post in Post.objects.filter(pk__in=touched).select_related("match_item"):
        upsert_item_for_post(post)
    # Đọc ảnh MỚI của bài đăng bằng DeepSeek (giấy báo tử, bia mộ, danh sách mộ…), có giới hạn mỗi lượt để
    # kiểm soát chi phí; ảnh đã đọc không đọc lại. Nhập người trong ảnh danh sách thành bản ghi nguồn cộng đồng.
    images = {}
    from . import llm
    if llm.enabled() and settings.MATCHING.get("IMAGES_PER_RUN", 0):
        from .image_reader import read_posts
        try:
            images = read_posts(limit=settings.MATCHING["IMAGES_PER_RUN"],
                                progress=(lambda i, n: progress("images", i)) if progress else None)
        except Exception:  # lỗi đọc ảnh không được làm hỏng lượt quét
            log.exception("Đọc ảnh bài đăng thất bại")
    n_rec = sync_records(full=full, progress=step("records"))
    if nightly:
        # Quét lại các bài còn mở, chưa thuộc case, với ngưỡng thấp hơn (cặp đã tính được dùng lại)
        stats = process_dirty(threshold=settings.MATCHING["NIGHTLY_THRESHOLD"], only_dirty=False,
                              progress=step("match"))
    else:
        stats = process_dirty(only_dirty=not full, progress=step("match"))
    stats.update({"posts_rebuilt": len(touched), "records_synced": n_rec, "llm_reranked": rerank_pending(),
                  "images_read": images.get("read", 0), "images_useful": images.get("useful", 0)})
    log.info("matching run: %s", stats)
    return stats
