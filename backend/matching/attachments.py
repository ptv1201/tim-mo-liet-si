"""File đính kèm bài đăng: tự tải file danh sách được chia sẻ trong bài và nạp nếu có ích (luật D13).

Nguồn file:
- người đăng tải file lên cùng bài (Excel .xlsx, CSV; PDF/Word chỉ lưu lại, không đọc tự động);
- link chia sẻ trong nội dung bài: Google Sheets, Google Drive, link trực tiếp tới .xlsx/.csv.
  Hệ thống tự tải về (tối đa MAX_BYTES), chỉ khi bài ĐÃ ĐƯỢC DUYỆT.

File lưu ở MEDIA_ROOT/post_files/<năm>/<tháng>/ (mặc định backend/media/post_files/).

"Có ích" = có ít nhất MIN_ROWS dòng có họ tên liệt sĩ trong các sheet có cột họ tên. Mọi sheet đều được đọc
(một file có thể gồm nhiều danh sách: theo trung đoàn, theo tỉnh, theo nghĩa trang); tên sheet nói về đơn vị /
nghĩa trang được dùng làm giá trị mặc định (VD sheet "Trung đoàn 670").

Chống trùng khi nạp:
1. Trùng với bản ghi ĐÃ CÓ ở nguồn khác (cùng họ tên chuẩn hóa + cùng năm sinh + cùng năm hy sinh, dòng phải
   có ít nhất một năm): không nạp, chỉ đếm. VD danh sách đã có trong file 600.000 mộ.
2. Trùng trong chính file (cùng khóa trên): chỉ nạp một lần.
3. Bài có CẢ ẢNH lẫn FILE cùng nội dung: người đọc từ ảnh của CHÍNH BÀI ĐÓ trùng tên (năm không mâu thuẫn) với
   một dòng trong file thì giữ dòng file (gõ sẵn, đủ cột hơn, không phải máy đọc), xóa bản ghi đọc từ ảnh.
   Ngược lại, ảnh đọc sau file thì người đã có trong file không được nhập lại (image_reader.list_people).
Dữ liệu nạp vào: nguồn ATTACH_SOURCE, loại cộng đồng, CHƯA XÁC MINH, mỗi dòng trỏ về bài và file gốc.
"""
import hashlib
import logging
import re
import urllib.request
from pathlib import Path

from django.core.files.base import ContentFile
from django.utils import timezone

from .importing import RecordSync
from .models import MartyrRecord, MatchItem
from .normalize import norm, norm_name

log = logging.getLogger(__name__)
ATTACH_SOURCE = "Đóng góp cộng đồng – file danh sách đính kèm bài đăng"
MAX_BYTES = 30 * 1024 * 1024
MIN_ROWS = 3
SHEET_EXT = (".xlsx", ".csv")
KEEP_EXT = (".pdf", ".doc", ".docx", ".xls", ".txt", ".odt", ".ods")

_SHEETS = re.compile(r"https?://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]{20,})")
_DRIVE = re.compile(r"https?://drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:\S*?&)?id=)([A-Za-z0-9_-]{20,})")
_DIRECT = re.compile(r"https?://[^\s\"'<>]+?\.(?:xlsx|csv)(?:\?[^\s\"'<>]*)?(?=[\s\"'<>)]|$)", re.I)


def find_links(text: str) -> list[tuple[str, str]]:
    """Link chia sẻ file trong nội dung bài -> [(link hiển thị, link tải)]."""
    out, seen = [], set()
    for m in _SHEETS.finditer(text or ""):
        fid = m.group(1)
        if fid not in seen:
            seen.add(fid)
            out.append((f"https://docs.google.com/spreadsheets/d/{fid}",
                        f"https://docs.google.com/spreadsheets/d/{fid}/export?format=xlsx"))
    for m in _DRIVE.finditer(text or ""):
        fid = m.group(1)
        if fid not in seen:
            seen.add(fid)
            out.append((f"https://drive.google.com/file/d/{fid}",
                        f"https://drive.google.com/uc?export=download&id={fid}"))
    for m in _DIRECT.finditer(text or ""):
        url = m.group(0)
        if url not in seen and "google.com" not in url:
            seen.add(url)
            out.append((url, url))
    return out


def discover(posts) -> int:
    """Tạo PostFile (chờ tải) cho mỗi link file trong bài đã duyệt. Trả về số file mới."""
    from community.models import PostFile
    n = 0
    for post in posts:
        for shown, _ in find_links(post.title + "\n" + (post.body or "")):
            _, created = PostFile.objects.get_or_create(post=post, url=shown[:1000])
            n += created
    return n


def _download(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (tim-mo-liet-si; file-dinh-kem)"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f"File lớn hơn {MAX_BYTES // 1024 // 1024} MB")
        cd = resp.headers.get("Content-Disposition", "")
        ctype = resp.headers.get("Content-Type", "")
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    name = urllib.request.unquote(m.group(1)) if m else ""
    if data[:2] == b"PK":
        return data, name if name.lower().endswith(".xlsx") else (Path(name).stem or "bang_tinh") + ".xlsx"
    if "html" in ctype or data.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        raise ValueError("Link không cho tải trực tiếp (file không công khai, hoặc quá lớn để Google cho tải tự động)")
    if "csv" in ctype or name.lower().endswith(".csv") or url.lower().split("?")[0].endswith(".csv"):
        return data, name or "danh_sach.csv"
    raise ValueError(f"Không phải file bảng tính (loại: {ctype or 'không rõ'})")


def _download_url(shown: str) -> str:
    for _, dl in find_links(shown):
        return dl
    return shown


def fetch(pf) -> bool:
    """Tải file của một link (nếu chưa tải). False nếu lỗi (ghi vào pf.note)."""
    if pf.file:
        return True
    try:
        data, name = _download(_download_url(pf.url))
    except Exception as e:  # mạng, quyền truy cập, quá lớn
        pf.status, pf.note, pf.processed_at = pf.Status.ERROR, str(e)[:500], timezone.now()
        pf.save(update_fields=["status", "note", "processed_at"])
        return False
    pf.original_name = name[:255]
    pf.size = len(data)
    pf.content_hash = hashlib.sha256(data).hexdigest()
    pf.file.save(f"p{pf.post_id}_{re.sub(r'[^A-Za-z0-9._-]', '_', name)[-80:]}", ContentFile(data), save=False)
    pf.save()
    return True


def _key(name: str, by, dy):
    """Khóa chống trùng: chỉ dùng khi có ít nhất một năm (tên trùng nhau rất nhiều)."""
    return (norm_name(name), by, dy) if (by or dy) else None


def _existing_keys(names: set[str], exclude_prefix: str, exclude_ids: set) -> set:
    keys, names = set(), list(names)
    for i in range(0, len(names), 500):
        for rid, nm, by, dy, ref, src in (
                MatchItem.objects.filter(kind=MatchItem.Kind.RECORD, norm_name__in=names[i:i + 500])
                .values_list("record_id", "norm_name", "birth_year", "death_year", "record__source_ref",
                             "record__source")):
            if src == ATTACH_SOURCE and (ref or "").startswith(exclude_prefix):
                continue  # lần nạp trước của chính file này
            if rid in exclude_ids:
                continue  # đọc từ ảnh của chính bài: xử lý riêng (file thay thế)
            if by or dy:
                keys.add((nm, by, dy))
    return keys


def _compatible(a, b) -> bool:
    return not a or not b or a == b


def process(pf) -> dict:
    """Đọc file, nạp danh sách nếu có ích. Chạy lại không nhân đôi (mã dòng = bài + file + băm nội dung dòng)."""
    from community.models import PostFile
    from .excel_import import ExcelImportError, read_all_sheets
    from .image_reader import LIST_SOURCE
    post = pf.post
    name = (pf.original_name or pf.file.name or "").lower()
    stats = {"rows": 0, "imported": 0, "dup_existing": 0, "dup_in_file": 0, "replaced_image_records": 0}
    if not name.endswith(SHEET_EXT):
        pf.status = PostFile.Status.STORED
        pf.note = "Đã lưu file. Chỉ bảng tính .xlsx/.csv mới được đọc tự động" + (
            " (.xls: mở bằng Excel và lưu thành .xlsx)." if name.endswith(".xls") else ".")
        pf.processed_at = timezone.now()
        pf.save(update_fields=["status", "note", "processed_at"])
        return stats
    data = pf.file.read()
    pf.file.close()
    try:
        sheets = read_all_sheets(data, name, ATTACH_SOURCE)
    except ExcelImportError as e:
        pf.status, pf.note, pf.processed_at = PostFile.Status.ERROR, str(e)[:500], timezone.now()
        pf.save(update_fields=["status", "note", "processed_at"])
        return stats
    total = sum(res.rows_ok for res, _ in sheets)
    stats["rows"] = total
    pf.sheets = [{"sheet": res.sheet, "rows": res.rows_ok, "columns": list(res.mapping.values())[:12]}
                 for res, _ in sheets]
    if total < MIN_ROWS:
        pf.status, pf.processed_at = PostFile.Status.NOT_USEFUL, timezone.now()
        pf.note = "Không thấy danh sách liệt sĩ (cần cột 'Họ tên' và ít nhất vài dòng)."
        pf.save(update_fields=["status", "note", "sheets", "processed_at"])
        return stats

    prefix = f"p{post.pk}-f{pf.pk}-"
    all_names = {norm_name(rec.full_name) for _, items in sheets for rec, _ in items}
    # Bản ghi đọc từ ẢNH của chính bài này: trùng tên với dòng trong file thì file thay thế
    img_recs: dict[str, list] = {}
    for r in MartyrRecord.objects.filter(source=LIST_SOURCE, raw__post_id=post.pk):
        img_recs.setdefault(norm_name(r.full_name), []).append(r)
    existing = _existing_keys(all_names, prefix, {r.pk for rs in img_recs.values() for r in rs})
    replaced = set()
    sync = RecordSync(ATTACH_SOURCE, [
        "full_name", "aliases", "birth_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
        "death_year", "death_place", "death_reason", "cemetery", "grave_location", "father_name", "mother_name",
        "relatives", "raw", "source_url", "provider_name", "collected_at"], match_now=True, log=lambda m: None)
    # Lượt 1: chọn dòng giữ lại. Dòng lặp trong file (cùng người ở sheet khác) KHÔNG bị vứt: các ô nó có mà dòng
    # đã giữ còn trống (đơn vị, cấp bậc, nơi an táng…) được bổ sung vào dòng đã giữ.
    kept: dict = {}          # khóa -> (bản ghi, mã băm dòng đầu tiên = mã bản ghi ổn định)
    order: list = []         # [(bản ghi, mã băm)] theo thứ tự, gồm cả dòng không có khóa
    per_sheet: dict = {}
    fill = ["birth_year", "death_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
            "death_place", "death_reason", "cemetery", "grave_location", "father_name", "mother_name", "relatives"]
    for res, items in sheets:
        for rec, h in items:
            k = _key(rec.full_name, rec.birth_year, rec.death_year)
            if k and k in existing:
                stats["dup_existing"] += 1
                continue
            if k and k in kept:
                first, _ = kept[k]
                added = [f for f in fill if not getattr(first, f) and getattr(rec, f)]
                for f in added:
                    setattr(first, f, getattr(rec, f))
                if added:
                    stats["enriched"] = stats.get("enriched", 0) + 1
                others = first.raw.setdefault("_sheets_khac", [])
                if rec.raw.get("_sheet") not in others:
                    others.append(rec.raw.get("_sheet"))
                stats["dup_in_file"] += 1
                continue
            if k:
                kept[k] = (rec, h)
            order.append((rec, h))
            per_sheet[res.sheet] = per_sheet.get(res.sheet, 0) + 1
    for s_ in pf.sheets:
        s_["imported"] = per_sheet.get(s_["sheet"], 0)
    # Lượt 2: nạp. Mã bản ghi = mã băm dòng đầu tiên (ổn định); mã nội dung tính SAU khi bổ sung để lần chạy lại
    # nhận ra bản ghi đã đổi.
    from .importing import row_hash
    now = timezone.now()
    for rec, h in order:
        for img in img_recs.get(norm_name(rec.full_name), []):
            if _compatible(img.birth_year, rec.birth_year) and _compatible(img.death_year, rec.death_year):
                replaced.add(img.pk)
        rec.source_ref = f"{prefix}{h[:15]}"
        rec.source_url = (pf.url or post.external_url or "")[:500]
        rec.raw = {**rec.raw, "post_id": post.pk, "file_id": pf.pk}
        rec.collected_at = now
        rec.verification_note = "Từ file danh sách đính kèm bài đăng; người đăng tự tổng hợp, cần đối chiếu."
        text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
        years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
        rec.search_text = " " + norm(f"{text} {years}") + " "
        sync.add(rec, row_hash({**{k: str(v) for k, v in rec.raw.items()},
                                **{f: str(getattr(rec, f) or "") for f in fill}}))
    st = sync.finish()
    if replaced:
        MartyrRecord.objects.filter(pk__in=replaced).delete()
    stats.update(imported=st.new + st.changed + st.unchanged, new=st.new, replaced_image_records=len(replaced))
    pf.status = PostFile.Status.IMPORTED
    pf.imported_records = stats["imported"]
    pf.skipped_duplicates = stats["dup_existing"] + stats["dup_in_file"]
    pf.note = (f"Đọc {len(sheets)} sheet, {total:,} dòng có họ tên; nạp {stats['imported']:,}; bỏ "
               f"{stats['dup_existing']:,} dòng đã có ở nguồn khác, {stats['dup_in_file']:,} dòng lặp trong file"
               f" (lấy thêm thông tin của {stats.get('enriched', 0):,} dòng lặp vào bản ghi chính)"
               + (f"; thay {len(replaced)} bản ghi đọc từ ảnh của bài" if replaced else "") + ".")[:500]
    pf.processed_at = timezone.now()
    pf.save()
    if st.new or st.changed:
        MatchItem.objects.exclude(kind=MatchItem.Kind.RECORD).filter(active=True).update(dirty=True)
    return stats


def file_names_for_post(post_id: int) -> set[str]:
    """Tên (chuẩn hóa) các liệt sĩ đã nạp từ file của bài: ảnh đọc sau không nhập trùng."""
    return {norm_name(n) for n in MartyrRecord.objects.filter(source=ATTACH_SOURCE, raw__post_id=post_id)
            .values_list("full_name", flat=True)}


def run(limit: int | None = None, post_ids=None) -> dict:
    """Tìm link file trong bài đã duyệt, tải và nạp các file đang chờ. Dùng trong lượt quét và lệnh fetch_post_files."""
    from community.models import Post, PostFile, ReviewStatus
    posts = Post.objects.filter(review_status=ReviewStatus.APPROVED)
    if post_ids:
        posts = posts.filter(pk__in=post_ids)
    found = discover(posts.only("pk", "title", "body"))
    todo = PostFile.objects.filter(status=PostFile.Status.PENDING, post__review_status=ReviewStatus.APPROVED)
    if post_ids:
        todo = todo.filter(post_id__in=post_ids)
    out = {"links_found": found, "files": 0, "imported_records": 0, "errors": 0, "not_useful": 0}
    for pf in todo.select_related("post").order_by("pk")[: limit or None]:
        if pf.url and not fetch(pf):
            out["errors"] += 1
            continue
        try:
            st = process(pf)
        except Exception as e:  # file hỏng: ghi lỗi, không làm hỏng lượt quét
            log.exception("Không xử lý được file %s", pf.pk)
            pf.status, pf.note, pf.processed_at = PostFile.Status.ERROR, str(e)[:500], timezone.now()
            pf.save(update_fields=["status", "note", "processed_at"])
            out["errors"] += 1
            continue
        out["files"] += 1
        out["imported_records"] += st.get("imported", 0)
        out["not_useful"] += pf.status == PostFile.Status.NOT_USEFUL
    return out
