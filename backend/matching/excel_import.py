"""Nhập danh sách liệt sĩ từ file Excel/CSV BẤT KỲ (không cần đúng mẫu cột).

Các trường hợp file thật hay gặp và cách xử lý:

| Trường hợp                                        | Xử lý                                                        |
|---------------------------------------------------|--------------------------------------------------------------|
| Tiêu đề không ở dòng 1 (có dòng tên đơn vị, STT…)  | Dò 20 dòng đầu, chọn dòng có nhiều tên cột nhận ra nhất       |
| Tên cột khác nhau ("Họ và tên", "Tên liệt sĩ"…)    | Bảng từ đồng nghĩa, so sau khi bỏ dấu, chữ thường             |
| Họ / Tên đệm / Tên tách 3 cột                      | Ghép lại thành họ tên                                         |
| Quê tách cột Xã / Huyện / Tỉnh                     | Ghép thành "xã, huyện, tỉnh"                                  |
| Nhiều sheet                                       | Chọn sheet có tiêu đề khớp nhiều nhất (hoặc chỉ định --sheet)  |
| Năm là số thực (1950.0) hoặc ô ngày (datetime)     | Đổi về số năm / chuỗi dd/mm/yyyy                              |
| "Chưa rõ", "Không rõ", "-", "?"                    | Coi là trống                                                  |
| Dòng trống, dòng "Tổng cộng", dòng không có tên     | Bỏ qua, có đếm                                               |
| Không có cột mã                                   | Mã = băm nội dung dòng: nạp lại file không nhân đôi            |
| Năm ngoài 1880 – nay                              | Bỏ năm đó, ghi cảnh báo theo số dòng                          |
| File .xls (Excel 97–2003)                          | Báo lỗi rõ ràng: mở bằng Excel rồi "Lưu thành .xlsx"          |
| CSV mã hóa UTF-8 có BOM hoặc Windows-1258          | Thử lần lượt                                                  |
| Ô bị gộp (merged)                                  | Chế độ chỉ đọc trả None cho ô gộp phụ: coi là trống           |

Dữ liệu nhập vào luôn gắn nguồn do người nhập đặt tên, loại "cộng đồng", trạng thái "chưa xác minh" (luật D09).
"""
import csv
import unicodedata
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from django.utils import timezone

from .importing import RecordSync, row_hash
from .models import MartyrRecord, MatchItem
from .normalize import is_nameless, norm

HEADER_SCAN_ROWS = 20
MAX_PREVIEW = 10
EMPTY = {"", "chua ro", "khong ro", "khong", "-", "--", "?", "none", "null", "n a", "k ro"}

# trường -> các tên cột có thể gặp (đã bỏ dấu, chữ thường). Thứ tự: khớp nguyên văn trước, khớp chứa sau.
SYNONYMS: dict[str, list[str]] = {
    "source_ref": ["ma", "ma ls", "ma liet si", "ma ho so", "id", "so ho so", "ma so"],
    "full_name": ["ho ten", "ho va ten", "ho ten liet si", "ten liet si", "ho ten ls", "liet si", "ho va ten liet si"],
    "surname": ["ho"],
    "middle": ["ten dem", "dem", "chu dem"],
    "given": ["ten"],
    "aliases": ["ten goi khac", "ten khac", "bi danh"],
    "birth": ["nam sinh", "ngay sinh", "sinh nam", "ns", "ngay thang nam sinh"],
    "hometown": ["que quan", "nguyen quan", "que", "dia chi que quan", "noi sinh"],
    "commune": ["xa", "phuong xa", "xa phuong", "xa phuong thi tran"],
    "district": ["huyen", "quan huyen", "huyen quan", "huyen thi"],
    "province": ["tinh", "tinh thanh", "tinh thanh pho", "tinh tp"],
    "unit": ["don vi", "don vi khi hy sinh", "don vi chien dau", "phien hieu don vi"],
    "rank": ["cap bac"],
    "position": ["chuc vu"],
    "enlist": ["nhap ngu", "ngay nhap ngu", "nam nhap ngu"],
    "death": ["ngay hy sinh", "ngay hi sinh", "nam hy sinh", "nam hi sinh", "hy sinh", "hi sinh", "ngay mat"],
    "death_place": ["noi hy sinh", "noi hi sinh", "dia diem hy sinh", "dia diem hi sinh"],
    "death_reason": ["ly do hy sinh", "ly do hi sinh", "truong hop hy sinh"],
    "cemetery": ["nghia trang", "noi an tang", "an tang tai", "noi chon cat", "ten nghia trang"],
    "grave_location": ["vi tri mo", "so mo", "vi tri", "khu mo", "lo mo"],
    "father": ["ho ten cha", "ten cha", "cha", "bo"],
    "mother": ["ho ten me", "ten me", "me"],
    "relatives": ["than nhan", "nguoi than", "than nhan lien he"],
}
_YEAR = re.compile(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b")
_TOTAL_ROW = re.compile(r"^(tong|cong|tong cong|ghi chu)\b")


class ExcelImportError(Exception):
    pass


@dataclass
class ImportResult:
    sheet: str = ""
    header_row: int = 0
    mapping: dict = field(default_factory=dict)       # trường -> tên cột gốc
    unmapped: list = field(default_factory=list)       # cột không dùng tới
    rows_total: int = 0
    rows_ok: int = 0
    skipped: dict = field(default_factory=dict)        # lý do -> số dòng
    warnings: list = field(default_factory=list)       # cảnh báo theo số dòng (tối đa 50)
    nameless: int = 0                                  # mộ chưa rõ tên: vẫn nhập, không so khớp (luật M05)
    preview: list = field(default_factory=list)
    sync: dict = field(default_factory=dict)

    def skip(self, reason: str):
        self.skipped[reason] = self.skipped.get(reason, 0) + 1

    def warn(self, msg: str):
        if len(self.warnings) < 50:
            self.warnings.append(msg)

    def as_dict(self) -> dict:
        return dict(self.__dict__)


# ---------------------------------------------------------------------------
# Đọc file
# ---------------------------------------------------------------------------
def _read_rows(data: bytes, filename: str, sheet: str | None) -> dict[str, list[tuple]]:
    name = (filename or "").lower()
    if name.endswith(".xls"):
        raise ExcelImportError("File .xls (Excel 97–2003) chưa hỗ trợ. Mở bằng Excel và chọn Lưu thành → .xlsx.")
    if name.endswith(".csv") or name.endswith(".txt"):
        for enc in ("utf-8-sig", "cp1258", "cp1252"):
            try:
                text = unicodedata.normalize("NFC", data.decode(enc))  # cp1258 lưu dấu tách rời
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ExcelImportError("Không đọc được bảng mã của file CSV (thử lưu lại dạng UTF-8).")
        dialect = csv.Sniffer().sniff(text[:5000], delimiters=",;\t") if text.strip() else csv.excel
        return {"csv": [tuple(r) for r in csv.reader(io.StringIO(text), dialect)]}
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as e:  # file hỏng, sai định dạng
        raise ExcelImportError(f"Không mở được file Excel: {e}") from e
    sheets = [ws for ws in wb.worksheets if not sheet or ws.title == sheet]
    if not sheets:
        raise ExcelImportError(f"Không có sheet '{sheet}'. Các sheet: {[ws.title for ws in wb.worksheets]}")
    return {ws.title: list(ws.iter_rows(values_only=True)) for ws in sheets}


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float) and v.is_integer():
        v = int(v)  # 1950.0 -> 1950
    s = re.sub(r"\s+", " ", str(v)).strip().strip(" .,;:'\"")
    return "" if norm(s) in EMPTY else s


def match_header(cells) -> dict[str, int]:
    """Tên cột -> trường. Khớp nguyên văn trước, rồi mới khớp 'tên cột bắt đầu bằng từ đồng nghĩa'."""
    normed = [norm(_cell(c)) for c in cells]
    found: dict[str, int] = {}
    used: set[int] = set()
    for exact in (True, False):
        for fld, names in SYNONYMS.items():
            if fld in found:
                continue
            for i, h in enumerate(normed):
                if i in used or not h:
                    continue
                if any(h == n if exact else (len(n) > 2 and (h.startswith(n + " ") or h.endswith(" " + n)))
                       for n in names):
                    found[fld] = i
                    used.add(i)
                    break
    return found


def _find_header(rows: list[tuple]) -> tuple[int, dict[str, int]]:
    best = (-1, {})
    for i, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        m = match_header(row)
        ok = "full_name" in m or {"surname", "given"} <= m.keys() or "given" in m
        if ok and len(m) > len(best[1]):
            best = (i, m)
    return best


def _year(text: str, row_no: int, label: str, res: ImportResult) -> int | None:
    m = _YEAR.search(text or "")
    if not m:
        if text and re.search(r"\d{4}", text):
            res.warn(f"Dòng {row_no}: {label} '{text}' không hợp lệ (ngoài 1880–nay), đã bỏ.")
        return None
    y = int(m.group(1))
    if y > timezone.now().year:
        res.warn(f"Dòng {row_no}: {label} {y} lớn hơn năm hiện tại, đã bỏ.")
        return None
    return y


# ---------------------------------------------------------------------------
# Chuyển một dòng thành bản ghi
# ---------------------------------------------------------------------------
def _record(row: tuple, col: dict[str, int], row_no: int, res: ImportResult, source_kind: str) -> MartyrRecord | None:
    def g(f):
        i = col.get(f)
        return _cell(row[i]) if i is not None and i < len(row) else ""

    name = g("full_name") or " ".join(x for x in (g("surname"), g("middle"), g("given")) if x)
    if not any(_cell(c) for c in row):
        res.skip("dòng trống")
        return None
    if not name:
        first = norm(next((_cell(c) for c in row if _cell(c)), ""))
        res.skip("dòng tổng/ghi chú" if _TOTAL_ROW.match(first) else "thiếu họ tên")
        return None
    if is_nameless(name):
        res.nameless += 1
    hometown = g("hometown") or ", ".join(x for x in (g("commune"), g("district"), g("province")) if x)
    death = g("death")
    return MartyrRecord(
        full_name=name[:120], aliases=g("aliases")[:200], birth_year=_year(g("birth"), row_no, "năm sinh", res),
        hometown=hometown[:300], unit=g("unit")[:200], rank=g("rank")[:80], position=g("position")[:120],
        enlist_date=g("enlist")[:40], death_date=death[:40], death_year=_year(death, row_no, "năm hy sinh", res),
        death_place=g("death_place")[:500], death_reason=g("death_reason")[:300], cemetery=g("cemetery")[:500],
        grave_location=g("grave_location")[:120], father_name=g("father")[:120], mother_name=g("mother")[:120],
        relatives=g("relatives")[:300], source_kind=source_kind,
        verification=MartyrRecord.Verification.UNVERIFIED,
        verification_note="Nhập từ file Excel do người dùng tải lên; cần đối chiếu nguồn gốc.",
    )


_SHEET_PREFIX = re.compile(r"^\s*\d+[\s.\-_)]*")
_SHEET_COUNT = re.compile(r"\(\s*\d[\d.,]*\s*(ls|liet si|liệt sĩ|mo|mộ)?\s*\)?\s*$", re.I)


def sheet_hint(title: str) -> dict:
    """Tên sheet nói về đơn vị / nghĩa trang thì dùng làm giá trị mặc định cho dòng để trống.

    "03 Trung đoàn 670" -> unit "Trung đoàn 670"; "12 NTLS Khe Sanh (620 mộ)" -> cemetery "NTLS Khe Sanh".
    Tên sheet theo tỉnh ("09 Nam Định (1658 LS)") không dùng: đó là quê, không phải nơi an táng.
    """
    t = _SHEET_COUNT.sub("", _SHEET_PREFIX.sub("", title or "")).strip(" -–")
    n = norm(t)
    if re.search(r"\b(ntls|nghia trang)\b", n):
        return {"cemetery": t}
    if re.search(r"\b(trung doan|su doan|tieu doan|dai doi|lu doan|quan doan|benh vien|binh tram|e ?\d+|f ?\d+)\b", n):
        return {"unit": t}
    return {}


def read_all_sheets(data: bytes, filename: str, source: str,
                    source_kind: str = MartyrRecord.SourceKind.COMMUNITY) -> list[tuple[ImportResult, list]]:
    """Đọc MỌI sheet có dòng tiêu đề họ tên (khác import_file chỉ lấy một sheet). Không lưu gì.

    Trả về [(kết quả sheet, [(bản ghi chưa lưu, mã băm dòng), ...])]. raw của mỗi dòng có thêm "_sheet".
    """
    out = []
    for sheet_name, rows in _read_rows(data, filename, None).items():
        header_i, col = _find_header(rows)
        if header_i < 0:
            continue
        header = [_cell(c) for c in rows[header_i]]
        res = ImportResult(sheet=sheet_name, header_row=header_i + 1,
                           mapping={f: header[i] for f, i in col.items()},
                           unmapped=[h for i, h in enumerate(header) if h and i not in col.values()])
        hint = sheet_hint(sheet_name)
        items = []
        for i, row in enumerate(rows[header_i + 1:], start=header_i + 2):
            res.rows_total += 1
            rec = _record(row, col, i, res, source_kind)
            if rec is None:
                continue
            for k, v in hint.items():
                if not getattr(rec, k):
                    setattr(rec, k, v[:200])
            raw = {h: _cell(row[j]) for j, h in enumerate(header) if h and j < len(row) and _cell(row[j])}
            raw["_sheet"] = sheet_name
            rec.raw = raw
            rec.provider_name = source.strip()[:120]
            res.rows_ok += 1
            items.append((rec, row_hash(raw)))
        out.append((res, items))
    return out


def import_file(data: bytes, filename: str, source: str, *, dry_run: bool = True, sheet: str | None = None,
                source_kind: str = MartyrRecord.SourceKind.COMMUNITY, log=lambda m: None) -> ImportResult:
    if not source.strip():
        raise ExcelImportError("Cần đặt tên nguồn dữ liệu (VD: 'Danh sách liệt sĩ xã Hải Anh, 2026').")
    sheets = _read_rows(data, filename, sheet)
    # Chọn sheet có tiêu đề khớp nhiều cột nhất
    best = max(((name, *_find_header(rows)) for name, rows in sheets.items()), key=lambda t: len(t[2]))
    sheet_name, header_i, col = best
    if header_i < 0:
        raise ExcelImportError("Không tìm thấy dòng tiêu đề có cột họ tên (VD 'Họ tên', 'Họ và tên', 'Tên liệt sĩ') "
                               f"trong {HEADER_SCAN_ROWS} dòng đầu.")
    rows = sheets[sheet_name]
    header = [_cell(c) for c in rows[header_i]]
    res = ImportResult(sheet=sheet_name, header_row=header_i + 1,
                       mapping={f: header[i] for f, i in col.items()},
                       unmapped=[h for i, h in enumerate(header) if h and i not in col.values()])
    if "full_name" not in col and "given" in col and "surname" not in col:
        res.warn("Chỉ thấy cột 'Tên', không có cột họ: so khớp sẽ kém chính xác.")
    sync = None if dry_run else RecordSync(source.strip()[:200], [
        "full_name", "aliases", "birth_year", "hometown", "unit", "rank", "position", "enlist_date", "death_date",
        "death_year", "death_place", "death_reason", "cemetery", "grave_location", "father_name", "mother_name",
        "relatives", "raw", "collected_at"], match_now=True, log=log)
    now = timezone.now()
    for i, row in enumerate(rows[header_i + 1:], start=header_i + 2):
        res.rows_total += 1
        rec = _record(row, col, i, res, source_kind)
        if rec is None:
            continue
        raw = {h: _cell(row[j]) for j, h in enumerate(header) if h and j < len(row) and _cell(row[j])}
        h = row_hash(raw)
        rec.source_ref = (_cell(row[col["source_ref"]]) if "source_ref" in col and col["source_ref"] < len(row)
                          else "")[:100] or f"h{h[:15]}"
        rec.raw, rec.collected_at = raw, now
        rec.provider_name = source.strip()[:120]
        res.rows_ok += 1
        if len(res.preview) < MAX_PREVIEW:
            res.preview.append({"row": i, "full_name": rec.full_name, "birth_year": rec.birth_year,
                                "death_year": rec.death_year, "hometown": rec.hometown, "unit": rec.unit,
                                "cemetery": rec.cemetery, "source_ref": rec.source_ref})
        if sync is not None:
            text = " ".join(str(getattr(rec, f) or "") for f in MartyrRecord.SEARCH_FIELDS)
            years = " ".join(str(y) for y in (rec.birth_year, rec.death_year) if y)
            rec.search_text = " " + norm(f"{text} {years}") + " "
            sync.add(rec, h)
    if sync is not None:
        st = sync.finish()
        res.sync = {"new": st.new, "changed": st.changed, "unchanged": st.unchanged, "skipped": st.skipped,
                    "missing": st.missing}
        if st.new or st.changed:
            MatchItem.objects.exclude(kind=MatchItem.Kind.RECORD).filter(active=True).update(dirty=True)
    return res
