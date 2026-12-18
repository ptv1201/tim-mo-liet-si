"""Thu thập bài đăng (chữ + ảnh) mới nhất của một nhóm Facebook công khai bằng Selenium, để THỬ NGHIỆM.

Bảo vệ dữ liệu cá nhân (bắt buộc, không tắt được):
- Bạn tự đăng nhập trong cửa sổ Chrome do script mở; script không đọc hay lưu mật khẩu.
- Nội dung bài được CHE số điện thoại, email, số tài khoản, địa chỉ nhà trước khi ghi ra file.
- KHÔNG lưu tên hay link trang cá nhân người đăng; chỉ lưu mã ẩn danh (băm có muối) để biết các bài cùng một người.
- Chỉ lấy ảnh trong nội dung bài (bỏ ảnh đại diện).
Dữ liệu chỉ để thử nghiệm. Trước khi công khai trong ứng dụng, cần sự đồng ý của người đăng / quản trị nhóm.

Cài đặt:
    pip install selenium requests

Chạy:
    python crawl_facebook_group.py --limit 20            # thử 20 bài
    python crawl_facebook_group.py --limit 500           # 500 bài mới nhất
    python crawl_facebook_group.py --user 100003798825930 --limit 300
        # chỉ bài của MỘT thành viên trong nhóm (trang groups/<nhóm>/user/<id>); --limit = số bài MỚI cần lấy
Chạy ẩn; chỉ khi chưa/hết đăng nhập mới mở cửa sổ Chrome -> bạn đăng nhập -> script tự chạy tiếp.
Các lần sau dùng lại phiên đăng nhập (lưu trong crawler/.chrome-profile, đã loại khỏi git).
Chạy lại được: bài đã có trong file được bỏ qua.

Kết quả: ../crawl_data/facebook/posts.csv và ../crawl_data/facebook/images/<ma_bai>_<n>.jpg
"""
import argparse
import csv
import hashlib
import random
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.action_chains import ActionChains

DEFAULT_GROUP = "499561841419779"
ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT.parent / "crawl_data" / "facebook"
PROFILE_DIR = ROOT / ".chrome-profile"
SALT_FILE = OUT_DIR / ".salt"
MAX_ALBUM = 80  # số ảnh tối đa lấy cho một bài album (chế độ --user)
COLUMNS = ["MaBai", "NhomID", "ThuTu", "MaNguoiDang", "NoiDung", "SoAnh", "TepAnh", "LinkBai", "ThoiDiemThuThap"]

# ---------------------------------------------------------------- dữ liệu cá nhân
_PHONE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_BANK = re.compile(r"(?i)\b(stk|số tài khoản|so tai khoan|tk)\b\s*[:\-]?\s*[\d\s.]{6,24}")
_ADDRESS = re.compile(r"(?i)(số nhà|địa chỉ|ngõ|ngách|hẻm)\s*[:\-]?\s*[^\n,.;]{0,60}")


def redact(text: str) -> str:
    text = _EMAIL.sub("[email]", text or "")
    text = _BANK.sub("[tài khoản]", text)
    text = _PHONE.sub("[số điện thoại]", text)
    return _ADDRESS.sub(lambda m: m.group(1) + " [đã ẩn]", text)


def salt() -> str:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not SALT_FILE.exists():
        SALT_FILE.write_text(secrets.token_hex(16), encoding="utf-8")
    return SALT_FILE.read_text(encoding="utf-8").strip()


def anon(value: str, s: str) -> str:
    return hashlib.sha256((s + value).encode()).hexdigest()[:12] if value else ""


# ---------------------------------------------------------------- đọc bài trên trang
# Mỗi bài là một con trực tiếp của [role=feed] (trang nhóm), hoặc một khối [aria-posinset] ngoài cùng (trang bài của
# một thành viên trong nhóm: không có [role=feed], các [role=article] ở đó chỉ là khung rỗng).
# Đánh dấu bài đã đọc bằng data-ttm để không đọc lại.
JS_POST_NODES = r"""
const feed = document.querySelector('[role="feed"]');
const nodes = feed ? [...feed.children]
    : [...document.querySelectorAll('[aria-posinset]')].filter(a => !a.parentElement.closest('[aria-posinset]'));
"""
JS_NEW_POSTS = JS_POST_NODES + r"""
const out = [];
let n = Number(document.body.dataset.ttmN || 0);
for (const p of nodes) {
    if (p.dataset.ttm) continue;
    const msg = p.querySelector('[data-ad-rendering-role="story_message"]') || p.querySelector('[data-ad-preview="message"]');
    const imgs = [...p.querySelectorAll('img')]
        .filter(i => /scontent|fbcdn/.test(i.src) && (i.naturalWidth || i.width) >= 150)
        .map(i => i.src);
    const hasHeader = !!p.querySelector('a[href*="/user/"], h2, h3');
    if (!hasHeader) continue;                       // khung trống/đang tải
    if (!msg && imgs.length === 0) { p.dataset.ttm = 'skip'; continue; }
    p.dataset.ttm = 'seen';
    p.dataset.ttmIdx = String(++n); document.body.dataset.ttmN = String(n);
    // Album: feed chỉ hiện 4-5 ảnh kèm ô "+13"; lấy link ảnh đầu để mở trình xem ảnh và đi hết album
    const more = Math.max(0, ...[...p.querySelectorAll('div, span')].filter(e => e.children.length === 0)
        .map(e => (e.innerText || '').trim().match(/^\+(\d{1,3})$/)).filter(Boolean).map(m => Number(m[1])));
    const firstPhoto = [...p.querySelectorAll('a[href*="/photo"]')].map(a => a.href).find(h => /fbid=/.test(h)) || '';
    const userA = p.querySelector('a[href*="/user/"]');
    const m = userA ? userA.getAttribute('href').match(/\/user\/(\d+)/) : null;
    const photo = [...p.querySelectorAll('a[href*="fbid="]')].map(a => (a.getAttribute('href').match(/fbid=(\d+)/) || [])[1]).filter(Boolean);
    const link = [...p.querySelectorAll('a[href]')].map(a => a.href).find(h => /\/groups\/\d+\/(posts|permalink)\/\d+/.test(h)) || '';
    out.push({idx: n, text: msg ? msg.innerText : '', imgs: [...new Set(imgs)],
              uid: m ? m[1] : '', photo: photo, link: link, more: more, first_photo: firstPhoto});
}
return out;
"""
# Bấm "Xem thêm" trong nội dung bài để lấy đủ chữ
JS_EXPAND = r"""
let n = 0;
document.querySelectorAll('[role="feed"] [role="button"], [role="article"] [role="button"]').forEach(b => {
    if (/^(Xem thêm|See more)$/.test(b.innerText.trim()) && b.closest('[data-ad-rendering-role="story_message"], [data-ad-preview="message"]')) {
        b.click(); n++;
    }
});
return n;
"""


def make_driver(headless: bool) -> webdriver.Chrome:
    opts = webdriver.ChromeOptions()
    opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
    opts.add_argument("--window-size=1280,1000")
    opts.add_argument("--lang=vi-VN")
    opts.add_argument("--disable-notifications")
    if headless:
        opts.add_argument("--headless=new")
    return webdriver.Chrome(options=opts)


def logged_in(driver) -> bool:
    return any(c["name"] == "c_user" for c in driver.get_cookies())


def wait_for_login(driver, minutes: int = 10):
    driver.get("https://www.facebook.com/")
    if logged_in(driver):
        return
    driver.get("https://www.facebook.com/login")
    print(f"Hãy đăng nhập Facebook trong cửa sổ Chrome vừa mở (chờ tối đa {minutes} phút)…", flush=True)
    end = time.time() + minutes * 60
    while time.time() < end:
        time.sleep(3)
        try:
            if logged_in(driver):
                print("Đã đăng nhập.", flush=True)
                time.sleep(3)
                return
        except WebDriverException:
            pass
    raise SystemExit("Hết thời gian chờ đăng nhập.")


def try_permalink(driver, idx: int) -> str:
    """Rê chuột vào mốc thời gian của bài để Facebook gắn link thật (/groups/<id>/posts/<id>)."""
    try:
        links = driver.execute_script(
            "const p=document.querySelector('[data-ttm-idx=\"'+arguments[0]+'\"]');"
            "return p ? [...p.querySelectorAll('a[href^=\"?__cft__\"], a[href*=\"__cft__\"]')].filter(a=>!a.querySelector('img,svg')).slice(0,4) : [];",
            idx)
        for a in links:
            ActionChains(driver).move_to_element(a).pause(0.4).perform()
            href = a.get_attribute("href") or ""
            m = re.search(r"/groups/\d+/(?:posts|permalink)/(\d+)", href)
            if m:
                return href.split("?")[0]
    except WebDriverException:
        pass
    return ""


# Ảnh đang mở trong trình xem ảnh = ảnh fbcdn lớn nhất trên trang
JS_VIEWER_SRC = r"""
const im = [...document.images].filter(i => /scontent|fbcdn/.test(i.src) && i.naturalWidth >= 300)
    .sort((a, b) => b.naturalWidth * b.naturalHeight - a.naturalWidth * a.naturalHeight)[0];
return im ? im.src : '';
"""
JS_VIEWER_NEXT = r"""
const b = document.querySelector('[aria-label="Ảnh tiếp theo"], [aria-label="Next photo"]');
if (b) { b.click(); return true; } return false;
"""


def album_images(driver, first_photo: str, expected: int, cap: int) -> list[str]:
    """Mở ảnh đầu của bài trong tab mới, bấm "Ảnh tiếp theo" cho tới khi quay về ảnh đầu / đủ số ảnh."""
    main = driver.current_window_handle
    urls: list[str] = []
    try:
        driver.switch_to.new_window("tab")
        driver.get(first_photo)
        time.sleep(4)
        last = ""
        for _ in range(min(expected + 2, cap)):
            src = driver.execute_script(JS_VIEWER_SRC)
            if src == last:  # ảnh chưa kịp đổi
                time.sleep(2)
                src = driver.execute_script(JS_VIEWER_SRC)
            key = src.split("?")[0]
            if not src or key in {u.split("?")[0] for u in urls}:
                break  # hết album (quay vòng về ảnh đầu)
            urls.append(src)
            last = src
            if len(urls) >= expected or not driver.execute_script(JS_VIEWER_NEXT):
                break
            time.sleep(random.uniform(1.5, 2.5))
    except WebDriverException:
        pass
    finally:
        try:
            driver.close()
        finally:
            driver.switch_to.window(main)
    return urls


def download(url: str, path: Path) -> bool:
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200 and r.content:
            path.write_bytes(r.content)
            return True
    except requests.RequestException:
        pass
    return False


def content_key(author: str, text: str) -> str:
    """Facebook có thể hiện lại một bài cũ trong luồng; lần sau có thể không lấy được link thật
    nên mã bài khác. Khóa phụ "người đăng + nội dung" chặn việc ghi trùng."""
    t = re.sub(r"\s+", " ", text or "").strip()
    return f"{author}|{t[:400]}" if t else ""


def load_existing(path: Path) -> tuple[set[str], set[str], int]:
    if not path.exists():
        return set(), set(), 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    contents = {k for r in rows if (k := content_key(r["MaNguoiDang"], r["NoiDung"]))}
    return {r["MaBai"] for r in rows}, contents, len(rows)


def crawl(group: str, limit: int, show: bool, max_idle: int, user: str = ""):
    s = salt()
    out_csv = OUT_DIR / "posts.csv"
    img_dir = OUT_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    seen, seen_content, have = load_existing(out_csv)
    new_file = not out_csv.exists()
    # Mặc định chạy ẨN; chỉ khi phiên đăng nhập hết hạn mới mở cửa sổ Chrome cho người dùng đăng nhập
    driver = make_driver(not show)
    if not show:
        driver.get("https://www.facebook.com/")
        if not logged_in(driver):
            print("Cần đăng nhập Facebook: mở cửa sổ Chrome…", flush=True)
            driver.quit()
            driver = make_driver(False)
    added = 0
    try:
        wait_for_login(driver)
        if user:
            # Trang các bài của một thành viên trong nhóm; --limit tính theo số bài MỚI (file có thể đã có bài khác)
            driver.get(f"https://www.facebook.com/groups/{group}/user/{user}/?locale=vi_VN")
            target = have + limit
        else:
            # Sắp xếp "Bài viết mới" để lấy bài gần nhất trước
            driver.get(f"https://www.facebook.com/groups/{group}/?sorting_setting=CHRONOLOGICAL&locale=vi_VN")
            target = limit
        time.sleep(5)
        who = f" của thành viên {user}" if user else ""
        print(f"Đang lấy tối đa {target - have} bài mới{who} trong nhóm {group} (đã có {have} bài trong file)…", flush=True)
        with out_csv.open("a", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            if new_file:
                w.writeheader()
            idle, order = 0, have
            while added + have < target and idle < max_idle:
                driver.execute_script(JS_EXPAND)
                time.sleep(1.2)
                posts = driver.execute_script(JS_NEW_POSTS)
                for p in posts:
                    text = (p.get("text") or "").strip()
                    link = p.get("link") or try_permalink(driver, p["idx"])
                    m = re.search(r"/(?:posts|permalink)/(\d+)", link)
                    key = m.group(1) if m else anon(p.get("uid", "") + "|" + text[:300] + "|" + ",".join(p.get("photo") or [])
                                                    + "|" + ",".join(u.split("?")[0] for u in p["imgs"][:2]), s)
                    author = anon(p.get("uid", ""), s)
                    ckey = content_key(author, redact(text))
                    if key in seen or (ckey and ckey in seen_content):
                        continue
                    imgs = p["imgs"]
                    if user and p.get("more") and p.get("first_photo"):
                        # Bài album "+N ảnh" (thường là danh sách mộ nhiều trang): lấy đủ cả album
                        album = album_images(driver, p["first_photo"], len(imgs) + p["more"], MAX_ALBUM)
                        if len(album) > len(imgs):
                            imgs = album
                    files = []
                    for i, url in enumerate(imgs[:MAX_ALBUM if user else 10], 1):
                        fp = img_dir / f"{key}_{i}.jpg"
                        if download(url, fp):
                            files.append(fp.name)
                    order += 1
                    w.writerow({
                        "MaBai": key, "NhomID": group, "ThuTu": order, "MaNguoiDang": author,
                        "NoiDung": redact(text), "SoAnh": len(files), "TepAnh": ";".join(files), "LinkBai": link,
                        "ThoiDiemThuThap": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    })
                    f.flush()
                    seen.add(key)
                    if ckey:
                        seen_content.add(ckey)
                    added += 1
                    if added % 20 == 0 or added == 1:
                        print(f"  +{added} bài (tổng {added + have})", flush=True)
                    if added + have >= target:
                        break
                idle = 0 if posts else idle + 1
                # Cuộn chậm, ngẫu nhiên như người đọc thật
                driver.execute_script("window.scrollBy(0, arguments[0]);", random.randint(900, 1600))
                time.sleep(random.uniform(2.5, 4.5))
                if idle and idle % 5 == 0:
                    print(f"  không thấy bài mới sau {idle} lần cuộn…", flush=True)
    finally:
        driver.quit()
    print(f"Xong: thêm {added} bài (tổng {added + have}) -> {out_csv}")
    if idle >= max_idle:
        print("Dừng vì không tải thêm được bài (hết bài, hoặc Facebook đang chặn/yêu cầu xác minh).")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group", default=DEFAULT_GROUP, help="ID nhóm Facebook")
    p.add_argument("--limit", type=int, default=500, help="Tổng số bài cần có trong file")
    p.add_argument("--user", default="", help="Chỉ lấy bài của thành viên có ID này trong nhóm")
    p.add_argument("--show", action="store_true",
                   help="Luôn hiện cửa sổ Chrome (mặc định chạy ẩn, chỉ hiện khi cần đăng nhập)")
    p.add_argument("--headless", action="store_true", help=argparse.SUPPRESS)  # giữ cho lệnh cũ, nay là mặc định
    p.add_argument("--max-idle", type=int, default=15, help="Dừng sau N lần cuộn liên tiếp không có bài mới")
    args = p.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    crawl(args.group, args.limit, args.show, args.max_idle, args.user)


if __name__ == "__main__":
    main()
