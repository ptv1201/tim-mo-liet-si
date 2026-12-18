"""Thu thập danh sách mộ liệt sĩ THEO NGHĨA TRANG từ nguoiduado.vn bằng Selenium.

Bắt đầu từ https://www.nguoiduado.vn/danh-sach-nghia-trang (873 nghĩa trang, 12 nghĩa trang mỗi trang):
  1. Đọc mọi nghĩa trang -> ../crawl_data/nguoiduado_nghiatrang_ds.csv
     (tên, địa phương, có bảng danh sách không, đường dẫn file nguồn, danh sách ẢNH BIA MỘ).
  2. Vào từng nghĩa trang có bảng danh sách, đọc mọi trang (24 dòng mỗi trang)
     -> ../crawl_data/nguoiduado_nghiatrang.csv (họ tên, năm sinh, nguyên quán, ngày hy sinh, đơn vị lúc hy sinh,
     cấp bậc, VỊ TRÍ MỘ: lô / hàng / số mộ, tên nghĩa trang).

Cách trang hoạt động (đã kiểm tra):
- AngularJS: HTML ban đầu trống, dữ liệu do JavaScript tải về (có thể mất vài giây đến vài chục giây).
- Mỗi nghĩa trang trong danh sách gắn với một đối tượng có ImportStatus: 1 = đã nạp bảng danh sách (VD NTLS Ba Dốc
  1.122 liệt sĩ), 0 = chỉ có ảnh bia mộ, trang chi tiết hiện "Tổng 0 trang" (không phải lỗi tải).
- Mỗi dòng bảng gắn với đối tượng `n` có đủ trường; script đọc qua angular.element(tr).scope().n.

Chạy:
    python crawl_nguoiduado_nghiatrang.py --show --max-cemeteries 2 --max-pages 2   # demo: HIỆN Chrome để quan sát
    python crawl_nguoiduado_nghiatrang.py                                            # toàn bộ, chạy ẩn
Chạy lại được: nghĩa trang / ID đã có trong file được bỏ qua, nghĩa trang đang dở thì đọc tiếp từ trang đã lấy.
Nghỉ 1,5 giây giữa các trang để không làm nặng máy chủ của trang tình nguyện; ghi rõ nguồn khi sử dụng dữ liệu.
"""
import argparse
import csv
import re
import sys
import time
from pathlib import Path

from selenium.common.exceptions import JavascriptException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from crawl_nguoiduado import BASE, JS_PAGINATION, JS_READ_ROWS, NEXT_XPATH, clean, make_driver

LIST_URL = "https://www.nguoiduado.vn/danh-sach-nghia-trang"
ROOT = Path(__file__).resolve().parent
DS_CSV = ROOT.parent / "crawl_data" / "nguoiduado_nghiatrang_ds.csv"
OUT_CSV = ROOT.parent / "crawl_data" / "nguoiduado_nghiatrang.csv"
LIST_ROW = 'div[ng-repeat="n in Childrens.Items"]'
TABLE_ROW = "tr[ng-repeat]"

# Không lấy ảnh bia mộ (kể cả tên file ảnh): chỉ thu bảng danh sách dạng chữ.
DS_COLUMNS = ["MaNghiaTrang", "TenNghiaTrang", "TinhThanh", "MaDiaPhuong", "CoDanhSach", "FileNguon", "URL"]
FIELDS = [  # tên trường trong dữ liệu của trang -> cột CSV
    ("ID", "ID"), ("HoVaTen", "HoTenLietSi"), ("NamSinh", "NamSinh"), ("NguyenQuan", "QueQuan"),
    ("NgayHiSinh", "NgayHySinh"), ("DonViLucHySinh", "DonVi"), ("CapBacChucVu", "CapBacChucVu"),
    ("ViTriMo", "ViTriMo"), ("GhiChu", "GhiChu"), ("MaNghiaTrang", "MaNghiaTrang"), ("TenNghiaTrang", "TenNghiaTrang"),
]
COLUMNS = [c for _, c in FIELDS] + ["TinhThanh", "URL", "Trang"]

JS_ITEMS = """
const el = document.querySelector(arguments[0]);
if (!el) return null;
const s = window.angular.element(el).scope();
const c = s.Childrens || (s.$parent && s.$parent.Childrens);
return c ? {page: c.CurrentPage || null, items: JSON.parse(JSON.stringify(c.Items))} : null;
"""
JS_LINKS = """
return [...document.querySelectorAll('a[href*="/danh-sach-nghia-trang/"]')].map(a => a.getAttribute('href'));
"""
JS_PAGE = """
try { const s = window.angular.element(document.querySelector(arguments[0])).scope();
      return (s.Childrens || s.$parent.Childrens).CurrentPage || null; } catch (e) { return null; }
"""


def link_for(cid: int, links: list[str]) -> str:
    h = next((x for x in links if re.search(rf"-{cid}\.html$", x)), "")
    return BASE + h if h else ""


def wait_rows(driver, selector: str, seconds: int) -> bool:
    try:
        WebDriverWait(driver, seconds).until(lambda d: d.find_elements(By.CSS_SELECTOR, selector))
        return True
    except TimeoutException:
        return False


def click_next(driver, selector: str, seconds: int = 60) -> bool:
    links = [a for a in driver.find_elements(By.XPATH, NEXT_XPATH) if a.is_displayed()]
    if not links:
        return False
    before = driver.execute_script(JS_PAGE, selector)
    driver.execute_script("arguments[0].click();", links[0])
    WebDriverWait(driver, seconds).until(lambda d: (d.execute_script(JS_PAGE, selector) or before) != before)
    time.sleep(0.4)
    return True


def list_cemeteries(driver, delay: float, limit: int | None) -> list[dict]:
    driver.get(LIST_URL)
    if not wait_rows(driver, LIST_ROW, 90):
        raise SystemExit("Không tải được danh sách nghĩa trang.")
    out, seen = [], set()
    while True:
        data = driver.execute_script(JS_ITEMS, LIST_ROW) or {}
        links = driver.execute_script(JS_LINKS)
        for it in data.get("items") or []:
            if it["ID"] in seen:
                continue
            seen.add(it["ID"])
            out.append({
                "MaNghiaTrang": it["ID"], "TenNghiaTrang": clean(it.get("TenNghiaTrang")),
                "TinhThanh": clean(it.get("TenDiaPhuong")), "MaDiaPhuong": it.get("MaDiaPhuong") or "",
                "CoDanhSach": 1 if it.get("ImportStatus") == 1 else 0, "FileNguon": it.get("FileImportPath") or "",
                "URL": link_for(it["ID"], links),
            })
        info = driver.execute_script(JS_PAGINATION)
        print(f"  trang danh sách {data.get('page')}/{info.get('pages')}: {len(out)} nghĩa trang", flush=True)
        if limit and len(out) >= limit:
            return out[:limit]
        time.sleep(delay)
        if not click_next(driver, LIST_ROW):
            return out


def load_existing() -> tuple[set[str], dict[str, int], dict[str, int]]:
    if not OUT_CSV.exists():
        return set(), {}, {}
    ids, per, last = set(), {}, {}
    with OUT_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            ids.add(r["ID"])
            m = r.get("MaNghiaTrang", "")
            per[m] = per.get(m, 0) + 1
            if (r.get("Trang") or "").isdigit():
                last[m] = max(last.get(m, 1), int(r["Trang"]))
    return ids, per, last


def crawl_cemetery(driver, c: dict, writer, f, seen: set, have: int, start_page: int, max_pages: int | None,
                   delay: float, wait_seconds: int) -> int:
    driver.get(c["URL"])
    if not wait_rows(driver, TABLE_ROW, wait_seconds):
        print(f"    sau {wait_seconds} giây chưa có dòng nào (nghĩa trang chưa có bảng danh sách)", flush=True)
        return 0
    info = driver.execute_script(JS_PAGINATION)
    total, items = info.get("pages"), info.get("items")
    if items and have >= items and not max_pages:
        print(f"    đã đủ {have}/{items}, bỏ qua", flush=True)
        return 0
    print(f"    {items} liệt sĩ, {total} trang (đã có {have})", flush=True)
    page, added = 1, 0
    while page < start_page and click_next(driver, TABLE_ROW):  # đọc tiếp từ trang đang dở
        page += 1
    while True:
        rows = driver.execute_script(JS_READ_ROWS, TABLE_ROW)
        n = 0
        for row in rows:
            d = row.get("data") or {}
            rid = str(d.get("ID") or "")
            if not rid or rid in seen:
                continue
            rec = {out: clean(d.get(src)) for src, out in FIELDS}
            rec.update({"TinhThanh": c["TinhThanh"], "URL": BASE + (row.get("href") or ""), "Trang": page})
            writer.writerow(rec)
            seen.add(rid)
            n += 1
        f.flush()
        added += n
        if page == 1 or page % 20 == 0:
            print(f"    trang {page}/{total}: {len(rows)} dòng, ghi mới {n}", flush=True)
        if max_pages and page >= max_pages:
            break
        time.sleep(delay)
        if not click_next(driver, TABLE_ROW):
            break
        page += 1
    print(f"    xong {page} trang, ghi mới {added}", flush=True)
    return added


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--show", action="store_true", help="Hiện cửa sổ Chrome để quan sát (mặc định chạy ẩn)")
    p.add_argument("--max-cemeteries", type=int, default=None, help="Chỉ lấy N nghĩa trang đầu (để thử)")
    p.add_argument("--max-pages", type=int, default=None, help="Mỗi nghĩa trang chỉ lấy N trang (để thử)")
    p.add_argument("--delay", type=float, default=1.5, help="Số giây nghỉ giữa các trang")
    p.add_argument("--wait", type=int, default=60, help="Số giây chờ bảng của một nghĩa trang tải xong")
    p.add_argument("--all", action="store_true", help="Vào cả nghĩa trang chưa có bảng danh sách (thường rỗng)")
    p.add_argument("--out", type=Path, default=None,
                   help="File CSV kết quả (mặc định ../crawl_data/nguoiduado_nghiatrang.csv); danh sách nghĩa trang "
                        "ghi cạnh đó với đuôi _ds.csv. Dùng file riêng khi demo để không lẫn vào dữ liệu thật.")
    a = p.parse_args()
    global OUT_CSV, DS_CSV
    if a.out:
        OUT_CSV = a.out.resolve()
        DS_CSV = OUT_CSV.with_name(OUT_CSV.stem + "_ds.csv")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    driver = make_driver(a.show)
    try:
        print("Bước 1: đọc danh sách nghĩa trang…", flush=True)
        cems = list_cemeteries(driver, a.delay, a.max_cemeteries)
        with DS_CSV.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=DS_COLUMNS)
            w.writeheader()
            w.writerows(cems)
        with_list = [c for c in cems if c["CoDanhSach"] or a.all]
        print(f"{len(cems)} nghĩa trang; "
              f"{sum(1 for c in cems if c['CoDanhSach'])} nghĩa trang có bảng danh sách -> {DS_CSV}", flush=True)
        seen, per, last = load_existing()
        new_file = not OUT_CSV.exists()
        print(f"Bước 2: đọc bảng danh sách của {len(with_list)} nghĩa trang (file đang có {len(seen)} liệt sĩ)…",
              flush=True)
        added = 0
        with OUT_CSV.open("a", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            if new_file:
                w.writeheader()
            for i, c in enumerate(with_list, 1):
                if not c["URL"]:
                    continue
                key = str(c["MaNghiaTrang"])
                print(f"[{i}/{len(with_list)}] {c['TenNghiaTrang']} – {c['TinhThanh']}", flush=True)
                for attempt in range(1, 4):
                    try:
                        added += crawl_cemetery(driver, c, w, f, seen, per.get(key, 0), last.get(key, 1),
                                                a.max_pages, a.delay, a.wait)
                        break
                    except (TimeoutException, JavascriptException, WebDriverException) as e:
                        print(f"    lỗi {type(e).__name__} (lần {attempt}), thử lại sau 10 giây", flush=True)
                        time.sleep(10)
        print(f"Xong: thêm {added} liệt sĩ -> {OUT_CSV}")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
