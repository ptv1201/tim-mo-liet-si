"""
Crawl dữ liệu liệt sĩ - cựu chiến binh từ trang chinhsachquandoi.gov.vn
Sử dụng Selenium để điều hướng và trích xuất dữ liệu.
Hỗ trợ:
  - Lưu dữ liệu ra file CSV (UTF-8 BOM để mở tốt trên Excel)
  - Checkpoint: tự động lưu tiến trình, chạy lại sẽ tiếp tục từ chỗ dừng
  - Retry khi gặp lỗi mạng
  - Log chi tiết quá trình crawl
"""

import csv
import json
import os
import time
import logging
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
    StaleElementReferenceException,
)

# ========================= CẤU HÌNH =========================
BASE_URL = "http://chinhsachquandoi.gov.vn"
LIST_URL_TEMPLATE = (
    BASE_URL
    + "/liet-si-ccb.htm?p={page}"
    "&timkiem=&hoten=&quequan=&ngayhysinh="
    "&noihysinh=&noiantang=&nguoicaptin="
    "&thanghysinh=&namhysinh="
)
TOTAL_PAGES = 970           # Tổng số trang (xem ở nút [Trang cuối])
PAGE_LOAD_TIMEOUT = 30      # Timeout chờ trang load (giây)
WAIT_BETWEEN_REQUESTS = 1   # Thời gian chờ giữa các request (giây) - tránh bị block
MAX_RETRIES = 3             # Số lần thử lại khi gặp lỗi
OUTPUT_CSV = "lietsi_data.csv"
CHECKPOINT_FILE = "crawl_checkpoint.json"

# ========================= LOGGING =========================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("crawl_log.txt", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ========================= CÁC TRƯỜNG DỮ LIỆU =========================
# Span ID -> Tên cột CSV
DETAIL_FIELDS = {
    # --- Thông tin liệt sĩ ---
    "center_ucThongTinLietSiCCB_lblHoTenLietSy": "HoTenLietSi",
    "center_ucThongTinLietSiCCB_lblQueQuanLietSy": "QueQuan",
    "center_ucThongTinLietSiCCB_lblNgayNhapNguLietSy": "NgayNhapNgu",
    "center_ucThongTinLietSiCCB_lblCapBacLietSy": "CapBac",
    "center_ucThongTinLietSiCCB_lblChucVuLietSy": "ChucVu",
    "center_ucThongTinLietSiCCB_lblDonViLietSy": "DonVi",
    "center_ucThongTinLietSiCCB_lblNgayHySinhLietSy": "NgayHiSinh",
    "center_ucThongTinLietSiCCB_lblLyDoHySinhLietSy": "LyDoHiSinh",
    "center_ucThongTinLietSiCCB_lblDiaDiemHySinhLietSy": "DiaDiemHiSinh",
    "center_ucThongTinLietSiCCB_lblNoiAnTangLietSy": "NoiAnTang",
    # --- Thông tin người cung cấp ---
    "center_ucThongTinLietSiCCB_lblTenNguoiKhai": "NguoiCungCap_HoTen",
    "center_ucThongTinLietSiCCB_lblNamSinhNguoiKhai": "NguoiCungCap_NamSinh",
    "center_ucThongTinLietSiCCB_lblDienThoaiNguoiKhai": "NguoiCungCap_DienThoai",
    "center_ucThongTinLietSiCCB_lblDiaChiNguoiKhai": "NguoiCungCap_DiaChi",
    "center_ucThongTinLietSiCCB_lblNamNhapNguNguoiKhai": "NguoiCungCap_NamNhapNgu",
    "center_ucThongTinLietSiCCB_lblCapBacNguoiKhai": "NguoiCungCap_CapBac",
    "center_ucThongTinLietSiCCB_lblChucVuNguoiKhai": "NguoiCungCap_ChucVu",
    "center_ucThongTinLietSiCCB_lblDonViNguoiKhai": "NguoiCungCap_DonVi",
}

CSV_HEADERS = ["STT", "ID", "URL"] + list(DETAIL_FIELDS.values())


def create_driver(headless=False):
    """Khởi tạo Chrome WebDriver với các tùy chọn tối ưu."""
    chrome_options = Options()
    # Chạy ẩn trình duyệt (bỏ comment dòng dưới nếu muốn xem trình duyệt hoạt động)
    if headless:
        chrome_options.add_argument("--headless=new")
    # Trang chỉ chạy http: Chrome mới tự nâng lên https rồi trả về trang trống -> tắt tự nâng cấp
    chrome_options.add_argument("--disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeV2")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-images")  # Tắt ảnh để tải nhanh hơn
    chrome_options.add_argument("--window-size=1280,900")
    chrome_options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    # Tắt tải ảnh và CSS để tăng tốc
    prefs = {
        "profile.managed_default_content_settings.images": 2,
    }
    chrome_options.add_experimental_option("prefs", prefs)

    driver = webdriver.Chrome(options=chrome_options)
    driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
    return driver


def load_checkpoint():
    """Đọc checkpoint để tiếp tục crawl từ chỗ dừng."""
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            logger.info(
                f"Tìm thấy checkpoint: trang {data['last_page']}, "
                f"bản ghi thứ {data['last_index']}, "
                f"tổng đã crawl: {data['total_crawled']}"
            )
            return data
    return {"last_page": 1, "last_index": 0, "total_crawled": 0}


def save_checkpoint(page, index, total_crawled):
    """Lưu checkpoint."""
    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "last_page": page,
                "last_index": index,
                "total_crawled": total_crawled,
                "timestamp": datetime.now().isoformat(),
            },
            f,
            ensure_ascii=False,
            indent=2,
        )


def get_detail_links(driver, page_number):
    """
    Truy cập trang danh sách và lấy tất cả link chi tiết liệt sĩ.
    Trả về list các tuple (stt, id, url).
    """
    url = LIST_URL_TEMPLATE.format(page=page_number)
    logger.info(f"Đang tải trang danh sách {page_number}: {url}")

    for attempt in range(MAX_RETRIES):
        try:
            driver.get(url)
            # Chờ bảng dữ liệu xuất hiện
            WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "table.table-bordered tbody tr")
                )
            )
            break
        except (TimeoutException, WebDriverException) as e:
            logger.warning(
                f"Lỗi tải trang {page_number} (lần {attempt + 1}/{MAX_RETRIES}): {e}"
            )
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(3)

    # Lấy tất cả các dòng trong bảng
    rows = driver.find_elements(
        By.CSS_SELECTOR, "table.table-bordered tbody tr"
    )

    links = []
    for row in rows:
        try:
            # Lấy STT
            tds = row.find_elements(By.TAG_NAME, "td")
            if len(tds) < 2:
                continue
            stt = tds[0].text.strip()

            # Lấy link chi tiết
            anchor = tds[1].find_element(By.TAG_NAME, "a")
            href = anchor.get_attribute("href")
            # Trích xuất ID từ URL
            record_id = ""
            if "id=" in href:
                record_id = href.split("id=")[-1]

            links.append((stt, record_id, href))
        except NoSuchElementException:
            continue

    logger.info(f"Trang {page_number}: tìm thấy {len(links)} bản ghi")
    return links


def extract_detail(driver, url):
    """
    Truy cập trang chi tiết và trích xuất thông tin liệt sĩ.
    Trả về dict với các trường dữ liệu.
    """
    for attempt in range(MAX_RETRIES):
        try:
            driver.get(url)
            # Chờ bảng thông tin chi tiết xuất hiện
            WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div.lietsi_table table")
                )
            )
            break
        except (TimeoutException, WebDriverException) as e:
            logger.warning(
                f"Lỗi tải trang chi tiết (lần {attempt + 1}/{MAX_RETRIES}): {e}"
            )
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(3)

    data = {}
    for span_id, field_name in DETAIL_FIELDS.items():
        try:
            element = driver.find_element(By.ID, span_id)
            data[field_name] = element.text.strip()
        except NoSuchElementException:
            data[field_name] = ""

    return data


def init_csv(filepath):
    """Tạo file CSV với header nếu file chưa tồn tại."""
    if not os.path.exists(filepath):
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
            writer.writeheader()
        logger.info(f"Đã tạo file CSV: {filepath}")


def append_to_csv(filepath, row_data):
    """Ghi thêm một dòng dữ liệu vào file CSV."""
    with open(filepath, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writerow(row_data)


def crawl():
    """Hàm chính thực hiện crawl toàn bộ dữ liệu."""
    # Đọc checkpoint
    checkpoint = load_checkpoint()
    start_page = checkpoint["last_page"]
    start_index = checkpoint["last_index"]
    total_crawled = checkpoint["total_crawled"]

    # Khởi tạo CSV
    init_csv(OUTPUT_CSV)

    # Khởi tạo trình duyệt
    driver = create_driver()

    try:
        for page in range(start_page, TOTAL_PAGES + 1):
            logger.info(f"{'='*60}")
            logger.info(
                f"TRANG {page}/{TOTAL_PAGES} | Đã crawl: {total_crawled} bản ghi"
            )
            logger.info(f"{'='*60}")

            try:
                # Bước 1: Lấy danh sách link chi tiết từ trang hiện tại
                detail_links = get_detail_links(driver, page)
            except Exception as e:
                logger.error(f"Không thể tải trang {page}: {e}")
                # Lưu checkpoint và thử trang tiếp theo
                save_checkpoint(page + 1, 0, total_crawled)
                continue

            # Bước 2: Duyệt qua từng link chi tiết
            for idx, (stt, record_id, detail_url) in enumerate(detail_links):
                # Bỏ qua các bản ghi đã crawl (khi resume từ checkpoint)
                if page == start_page and idx < start_index:
                    continue

                logger.info(
                    f"  [{page}/{TOTAL_PAGES}] Bản ghi {idx + 1}/{len(detail_links)} "
                    f"- ID: {record_id}"
                )

                try:
                    # Bước 2a: Truy cập trang chi tiết và trích xuất dữ liệu
                    detail_data = extract_detail(driver, detail_url)

                    # Bước 2b: Tạo dòng dữ liệu đầy đủ
                    row = {
                        "STT": total_crawled + 1,
                        "ID": record_id,
                        "URL": detail_url,
                    }
                    row.update(detail_data)

                    # Bước 2c: Ghi vào CSV
                    append_to_csv(OUTPUT_CSV, row)
                    total_crawled += 1

                    logger.info(
                        f"    ✓ {detail_data.get('HoTenLietSi', 'N/A')} "
                        f"- {detail_data.get('QueQuan', 'N/A')}"
                    )

                except Exception as e:
                    logger.error(f"    ✗ Lỗi crawl ID {record_id}: {e}")

                # Lưu checkpoint sau mỗi bản ghi
                save_checkpoint(page, idx + 1, total_crawled)

                # Nghỉ giữa các request
                time.sleep(WAIT_BETWEEN_REQUESTS)

            # Reset start_index sau trang đầu tiên (khi resume)
            start_index = 0

            # Lưu checkpoint cuối trang
            save_checkpoint(page + 1, 0, total_crawled)
            logger.info(f"Hoàn thành trang {page}. Tổng: {total_crawled} bản ghi.")

    except KeyboardInterrupt:
        logger.info("Người dùng dừng chương trình (Ctrl+C)")
        save_checkpoint(page, idx, total_crawled)
    except Exception as e:
        logger.error(f"Lỗi không mong đợi: {e}")
        save_checkpoint(page, idx if 'idx' in dir() else 0, total_crawled)
    finally:
        driver.quit()
        logger.info(f"Đã đóng trình duyệt. Tổng bản ghi đã crawl: {total_crawled}")
        logger.info(f"Dữ liệu được lưu tại: {os.path.abspath(OUTPUT_CSV)}")


def read_known_ids(path):
    """ID liệt sĩ đã có trong file CSV (để chỉ mở trang chi tiết của bản ghi MỚI)."""
    if not os.path.exists(path):
        return set(), 0
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return {r.get("ID", "") for r in rows if r.get("ID")}, len(rows)


def update(out_path, headless=True, max_pages=None, stop_after_known=None, delay=WAIT_BETWEEN_REQUESTS):
    """CHẾ ĐỘ CẬP NHẬT (dùng cho nút "Cập nhật chinhsachquandoi" của admin).

    Duyệt các trang danh sách từ trang 1; ID đã có trong file thì bỏ qua (không mở trang chi tiết),
    ID mới thì mở trang chi tiết và GHI THÊM vào cuối file CSV. Dừng khi:
      - gặp trang danh sách rỗng (hết dữ liệu), hoặc
      - đã duyệt max_pages trang, hoặc
      - stop_after_known trang liên tiếp không có ID mới (nếu trang sắp xếp mới nhất lên đầu).
    In dòng "TIẾN ĐỘ …" sau mỗi trang để máy chủ hiển thị tiến độ cho admin.
    """
    known, n_rows = read_known_ids(out_path)
    init_csv(out_path)
    logger.info(f"File {out_path} đang có {n_rows} bản ghi ({len(known)} ID).")
    driver = create_driver(headless=headless)
    added, page, idle_pages, ok_pages = 0, 0, 0, 0
    try:
        while True:
            page += 1
            if max_pages and page > max_pages:
                break
            try:
                links = get_detail_links(driver, page)
            except Exception as e:
                logger.error(f"Không tải được trang danh sách {page}: {e}")
                print(f"TIẾN ĐỘ trang {page}: lỗi tải trang, bỏ qua | mới {added}", flush=True)
                continue
            if not links:
                logger.info(f"Trang {page} không còn bản ghi: hết danh sách.")
                break
            ok_pages += 1
            new_links = [x for x in links if x[1] and x[1] not in known]
            for stt, record_id, detail_url in new_links:
                try:
                    detail = extract_detail(driver, detail_url)
                    row = {"STT": n_rows + added + 1, "ID": record_id, "URL": detail_url, **detail}
                    append_to_csv(out_path, row)
                    known.add(record_id)
                    added += 1
                    logger.info(f"    + {detail.get('HoTenLietSi', '')} (ID {record_id})")
                except Exception as e:
                    logger.error(f"    ✗ Lỗi ID {record_id}: {e}")
                time.sleep(delay)
            idle_pages = 0 if new_links else idle_pages + 1
            print(f"TIẾN ĐỘ trang {page}/{TOTAL_PAGES}: {len(links)} dòng, {len(new_links)} mới | tổng mới {added}",
                  flush=True)
            if stop_after_known and idle_pages >= stop_after_known:
                logger.info(f"{idle_pages} trang liên tiếp không có bản ghi mới: dừng.")
                break
            time.sleep(delay)
    finally:
        driver.quit()
    if ok_pages == 0:
        print("LỖI: không tải được trang danh sách nào (trang web lỗi hoặc đổi giao diện).", flush=True)
        raise SystemExit(2)
    print(f"KẾT QUẢ: duyệt {ok_pages} trang, thêm {added} bản ghi mới vào {out_path}", flush=True)
    return added


if __name__ == "__main__":
    import argparse
    import sys
    for stream in (sys.stdout, sys.stderr):  # console Windows in được tiếng Việt
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Crawl chinhsachquandoi.gov.vn (mặc định: crawl toàn bộ có checkpoint)")
    ap.add_argument("--update", action="store_true",
                    help="Chế độ cập nhật: chỉ lấy chi tiết bản ghi chưa có trong --out, ghi thêm vào cuối file")
    ap.add_argument("--out", default=OUTPUT_CSV, help="File CSV (mặc định lietsi_data.csv)")
    ap.add_argument("--headless", action="store_true", help="Chạy ẩn trình duyệt")
    ap.add_argument("--max-pages", type=int, default=None, help="Chỉ duyệt N trang danh sách đầu")
    ap.add_argument("--stop-after-known", type=int, default=None,
                    help="Dừng khi N trang liên tiếp không có bản ghi mới")
    ap.add_argument("--delay", type=float, default=WAIT_BETWEEN_REQUESTS)
    args = ap.parse_args()
    if args.update:
        update(args.out, args.headless, args.max_pages, args.stop_after_known, args.delay)
    else:
        logger.info("=" * 60)
        logger.info("BẮT ĐẦU CRAWL DỮ LIỆU LIỆT SĨ - CỰU CHIẾN BINH")
        logger.info(f"Tổng số trang: {TOTAL_PAGES}")
        logger.info(f"File output: {OUTPUT_CSV}")
        logger.info("=" * 60)
        crawl()
        logger.info("HOÀN TẤT!")
