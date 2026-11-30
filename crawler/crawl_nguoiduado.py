"""Thu thập TOÀN BỘ hồ sơ liệt sĩ theo đơn vị từ nguoiduado.vn bằng Selenium.

Bắt đầu từ https://www.nguoiduado.vn/danh-sach-don-vi: lấy link mọi đơn vị (có phân trang),
rồi vào từng đơn vị lấy hết các trang danh sách liệt sĩ, ghi chung vào một file CSV.

Cách trang hoạt động (đã kiểm tra):
- Trang là ứng dụng AngularJS: HTML ban đầu trống, nội dung được JavaScript vẽ ra -> cần trình duyệt thật.
- Bảng chỉ hiện 4 cột (họ tên, năm sinh, quê quán, ngày hy sinh), nhưng mỗi dòng <tr ng-repeat="n in Childrens.Items">
  gắn với một đối tượng `n` có ĐỦ trường (nhập ngũ, cấp bậc, đơn vị, nơi hy sinh, nghĩa trang…).
  Script đọc đối tượng đó qua angular.element(tr).scope().n, nên không phải mở từng trang chi tiết
  (trang chi tiết cũng không có thêm trường nào).
- Phân trang bằng nút "»" (ng-click), 24 dòng mỗi trang.

Cài đặt:
    pip install selenium            (Selenium >= 4.6 tự tải chromedriver phù hợp)

Chạy:
    python crawl_nguoiduado.py                                   # toàn bộ đơn vị -> ../crawl_data/nguoiduado_all.csv
    python crawl_nguoiduado.py --url https://www.nguoiduado.vn/don-vi/<ten-don-vi>-<id>/   # chỉ một đơn vị
    python crawl_nguoiduado.py --max-pages 2 --show              # thử: mỗi đơn vị 2 trang, hiện trình duyệt

Chạy lại được: ID đã có trong file CSV được bỏ qua; đơn vị đã lấy đủ thì bỏ qua luôn.
Hãy crawl nhẹ nhàng (mặc định nghỉ 1,5 giây giữa các trang) và ghi rõ nguồn khi sử dụng dữ liệu.
"""
import argparse
import csv
import re
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import JavascriptException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_URL = "https://www.nguoiduado.vn/danh-sach-don-vi"
BASE = "https://www.nguoiduado.vn"
ROW_SELECTOR = 'tr[ng-repeat="n in Childrens.Items"]'
NEXT_XPATH = "//ul[contains(@class,'pagination')]//li[not(contains(@class,'disabled'))]/a[normalize-space()='»']"

# Cột CSV: tên trường trong dữ liệu của trang -> tên cột xuất ra
FIELDS = [
    ("ID", "ID"),
    ("HoVaTen", "HoTenLietSi"),
    ("NamSinh", "NamSinh"),
    ("QueQuan", "QueQuan"),
    ("NgayNhapNgu", "NgayNhapNgu"),
    ("CapBacChucVu", "CapBacChucVu"),
    ("DonVi", "DonVi"),                  # đơn vị chiến đấu, VD "c2, d1, e141, f7, qđ4"
    ("NgayHySinh", "NgayHySinh"),
    ("NoiHySinh", "NoiHySinh"),          # "Trường hợp HS/Nơi HS/Nơi mai táng"
    ("NguoiThan", "NguoiThan"),
    ("TenNghiaTrang", "TenNghiaTrang"),
    ("MaDonVi", "MaDonVi"),
    ("TenDonVi", "TenDonViGhiDanh"),
    ("TenQuanKhu", "QuanKhuQuanDoan"),
    ("Nguon", "Nguon"),
]
COLUMNS = [out for _, out in FIELDS] + ["URL", "Trang"]

# Đọc dữ liệu đầy đủ của từng dòng từ scope AngularJS
JS_READ_ROWS = """
const rows = document.querySelectorAll(arguments[0]);
return Array.from(rows).map(tr => {
    const a = tr.querySelector('a[href]');
    let n = null;
    try { n = window.angular.element(tr).scope().n; } catch (e) {}
    const cells = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim());
    return {data: n ? JSON.parse(JSON.stringify(n)) : null, href: a ? a.getAttribute('href') : '', cells: cells};
});
"""
JS_PAGINATION = """
try {
    const s = window.angular.element(document.querySelector('ul.pagination')).scope();
    return {pages: s.gupagination.totalpages || null, items: s.gupagination.totalitems || null};
} catch (e) { return {pages: null, items: null}; }
"""
# Link các đơn vị trên trang danh sách đơn vị (mỗi đơn vị có 2 link: ảnh và tên)
JS_UNIT_LINKS = """
const seen = new Map();
document.querySelectorAll('a[href^="/don-vi/"]').forEach(a => {
    const href = a.getAttribute('href'); const name = a.innerText.trim();
    if (!seen.has(href) || (name && !seen.get(href))) seen.set(href, name);
});
return Array.from(seen, ([href, name]) => ({href: href, name: name}));
"""


def make_driver(show: bool) -> webdriver.Chrome:
    opts = webdriver.ChromeOptions()
    if not show:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument("--lang=vi-VN")
    # Không tải ảnh cho nhanh và nhẹ cho máy chủ
    opts.add_experimental_option("prefs", {"profile.managed_default_content_settings.images": 2})
    return webdriver.Chrome(options=opts)


def clean(v) -> str:
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def unit_id(url: str) -> str:
    m = re.search(r"-(\d+)/?$", url)
    return m.group(1) if m else ""


def to_record(row: dict, page: int) -> dict:
    """Ưu tiên dữ liệu đầy đủ trong scope; nếu không có thì lấy 4 cột hiển thị trên bảng."""
    href = row.get("href") or ""
    url = BASE + href if href.startswith("/") else href
    data = row.get("data")
    if data:
        rec = {out: clean(data.get(src)) for src, out in FIELDS}
    else:
        cells = row.get("cells") or []
        m = re.search(r"-(\d+)\.html", href)
        rec = {out: "" for _, out in FIELDS}
        rec.update({
            "ID": m.group(1) if m else "",
            "HoTenLietSi": cells[0] if len(cells) > 0 else "",
            "NamSinh": cells[1] if len(cells) > 1 else "",
            "QueQuan": cells[2] if len(cells) > 2 else "",
            "NgayHySinh": cells[3] if len(cells) > 3 else "",
        })
    rec["URL"] = url
    rec["Trang"] = page
    return rec


# Trang hiện tại theo DỮ LIỆU đã tải (không dựa vào phần tử HTML, tránh lỗi "stale element"
# khi AngularJS vẽ lại bảng đúng lúc đang đọc)
JS_CURRENT_PAGE = """
try {
    const tr = document.querySelector(arguments[0]);
    const s = window.angular.element(tr).scope();
    return (s.Childrens || s.$parent.Childrens).CurrentPage || null;
} catch (e) { return null; }
"""
# Nhảy thẳng tới một trang (dùng khi tiếp tục sau lỗi, khỏi bấm "»" lại từ đầu)
JS_GOTO_PAGE = """
const s = window.angular.element(document.querySelector('ul.pagination')).scope();
s.$apply(function () { s.gupagination.page = arguments[0]; });
s.$apply(function () { s.pageChanged(arguments[0]); });
"""


def current_page(driver):
    return driver.execute_script(JS_CURRENT_PAGE, ROW_SELECTOR)


def go_next(driver, wait: WebDriverWait) -> bool:
    """Bấm "»". Trả về False nếu đã ở trang cuối."""
    links = driver.find_elements(By.XPATH, NEXT_XPATH)
    if not links:
        return False
    before = current_page(driver)
    driver.execute_script("arguments[0].click();", links[0])
    wait.until(lambda d: (current_page(d) or before) != before)  # đợi dữ liệu trang mới
    time.sleep(0.3)  # cho AngularJS vẽ xong bảng
    return True


def go_to_page(driver, wait: WebDriverWait, page: int):
    script = JS_GOTO_PAGE.replace("arguments[0]", str(int(page)))
    driver.execute_script(script)
    wait.until(lambda d: current_page(d) == page)
    time.sleep(0.3)


def load_existing(path: Path) -> tuple[set[str], dict[str, int], dict[str, int]]:
    """ID đã có trong CSV, số bản ghi theo từng đơn vị, và trang lớn nhất đã lấy của từng đơn vị."""
    if not path.exists():
        return set(), {}, {}
    ids, per_unit, last_page = set(), {}, {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("ID"):
                u = r.get("MaDonVi", "")
                ids.add(r["ID"])
                per_unit[u] = per_unit.get(u, 0) + 1
                if (r.get("Trang") or "").isdigit():
                    last_page[u] = max(last_page.get(u, 1), int(r["Trang"]))
    return ids, per_unit, last_page


def list_units(driver, wait: WebDriverWait, url: str) -> list[dict]:
    """Đọc mọi đơn vị trên trang danh sách đơn vị (đi qua các trang nếu có)."""
    driver.get(url)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href^="/don-vi/"]')))
    time.sleep(1)
    units: dict[str, str] = {}
    while True:
        for u in driver.execute_script(JS_UNIT_LINKS):
            if u["name"] or u["href"] not in units:
                units[u["href"]] = u["name"]
        links = [a for a in driver.find_elements(By.XPATH, NEXT_XPATH) if a.is_displayed()]
        if not links:
            break
        before = set(units)
        driver.execute_script("arguments[0].click();", links[0])
        time.sleep(2)
        if {u["href"] for u in driver.execute_script(JS_UNIT_LINKS)} <= before:
            break
    return [{"url": BASE + h, "name": n, "id": unit_id(h)} for h, n in units.items()]


def crawl_unit(driver, wait, url: str, writer, f, seen: set[str], have: int,
               max_pages: int | None, delay: float, progress: dict) -> int:
    """Lấy mọi trang liệt sĩ của một đơn vị, bắt đầu từ progress['page']. Trả về số bản ghi ghi mới."""
    driver.get(url)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ROW_SELECTOR)))
    wait.until(lambda d: current_page(d) is not None)
    info = driver.execute_script(JS_PAGINATION)
    total, items = info.get("pages"), info.get("items")
    if items and have >= items and not max_pages:
        print(f"  đã đủ {have}/{items} bản ghi, bỏ qua")
        return 0
    page = progress.get("page", 1)
    print(f"  {items or '?'} liệt sĩ, {total or '?'} trang (đã có {have}, bắt đầu từ trang {page})", flush=True)
    if page > 1:
        go_to_page(driver, wait, page)
    added = 0
    while True:
        progress["page"] = page
        rows = driver.execute_script(JS_READ_ROWS, ROW_SELECTOR)
        n_page = 0
        for row in rows:
            rec = to_record(row, page)
            if not rec["ID"] or rec["ID"] in seen:
                continue
            rec["MaDonVi"] = rec["MaDonVi"] or unit_id(url)
            writer.writerow(rec)
            seen.add(rec["ID"])
            n_page += 1
        f.flush()
        added += n_page
        full = sum(1 for r in rows if r.get("data"))
        if page == 1 or page % 20 == 0 or full < len(rows):
            print(f"    trang {page}/{total or '?'}: {len(rows)} dòng, ghi mới {n_page}"
                  + ("" if full == len(rows) else f" (chỉ {full} dòng có đủ trường)"), flush=True)
        if max_pages and page >= max_pages:
            break
        time.sleep(delay)
        if not go_next(driver, wait):
            break
        page += 1
    print(f"    xong: {page} trang, ghi mới {added}", flush=True)
    return added


def crawl(url: str, out: Path, max_pages: int | None, delay: float, show: bool, refresh: bool = False) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    seen, per_unit, last_page = load_existing(out)
    new_file = not out.exists() or out.stat().st_size == 0
    driver = make_driver(show)
    wait = WebDriverWait(driver, 40)
    added = 0
    try:
        if "/don-vi/" in url:
            units = [{"url": url, "name": "", "id": unit_id(url)}]
        else:
            units = list_units(driver, wait, url)
            print(f"Tìm thấy {len(units)} đơn vị: " + "; ".join(u["name"] or u["id"] for u in units))
        print(f"File {out} đang có {len(seen)} bản ghi.", flush=True)
        with out.open("a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            if new_file:
                writer.writeheader()
            for i, u in enumerate(units, 1):
                print(f"[{i}/{len(units)}] {u['name'] or u['url']}", flush=True)
                # Tiếp tục từ trang lớn nhất đã lấy của đơn vị này (đọc lại trang đó cho chắc)
                # --refresh (nút "Cập nhật nguoiduado" của admin): đơn vị có thêm liệt sĩ thì đọc lại từ trang 1,
                # vì bản ghi mới có thể được chèn vào giữa danh sách; ID đã có vẫn được bỏ qua.
                progress = {"page": 1 if refresh else last_page.get(u["id"], 1)}
                have = per_unit.get(u["id"], 0)
                for attempt in range(1, 6):  # mạng chập chờn: thử lại từ trang đang dở
                    try:
                        added += crawl_unit(driver, wait, u["url"], writer, f, seen, have,
                                            max_pages, delay, progress)
                        break
                    except (TimeoutException, JavascriptException, WebDriverException) as e:
                        print(f"    lỗi {type(e).__name__} ở trang {progress['page']} (lần {attempt}); "
                              "thử lại sau 10 giây từ trang đó…", file=sys.stderr, flush=True)
                        have = 0  # không bỏ qua đơn vị khi thử lại
                        time.sleep(10)
    finally:
        driver.quit()
    return added


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=DEFAULT_URL,
                   help="Trang danh sách đơn vị (mặc định) hoặc trang của MỘT đơn vị trên nguoiduado.vn")
    p.add_argument("--out", type=Path, default=None, help="File CSV kết quả (mặc định ../crawl_data/nguoiduado_all.csv)")
    p.add_argument("--max-pages", type=int, default=None, help="Chỉ lấy N trang đầu của mỗi đơn vị (để thử)")
    p.add_argument("--delay", type=float, default=1.5, help="Số giây nghỉ giữa hai trang")
    p.add_argument("--show", action="store_true", help="Hiện cửa sổ trình duyệt thay vì chạy ẩn")
    p.add_argument("--refresh", action="store_true",
                   help="Cập nhật: đơn vị có thêm liệt sĩ thì đọc lại từ trang 1 (bỏ qua ID đã có)")
    args = p.parse_args()

    for stream in (sys.stdout, sys.stderr):  # console Windows in được tiếng Việt
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if args.out is None:
        name = f"nguoiduado_{unit_id(args.url)}.csv" if "/don-vi/" in args.url else "nguoiduado_all.csv"
        args.out = Path(__file__).resolve().parent.parent / "crawl_data" / name

    t0 = time.time()
    added = crawl(args.url, args.out, args.max_pages, args.delay, args.show, args.refresh)
    print(f"KẾT QUẢ: thêm {added} bản ghi vào {args.out} sau {time.time() - t0:.0f} giây.", flush=True)


if __name__ == "__main__":
    main()
