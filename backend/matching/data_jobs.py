"""Cập nhật dữ liệu nguồn THEO YÊU CẦU của quản trị viên (3 nút trên app):

  1. "nguoiduado"        : chạy crawler/crawl_nguoiduado.py --refresh  -> import_nguoiduado
  2. "chinhsachquandoi"  : chạy crawler/crawl_lietsi.py --update       -> import_lietsi_ccb
  3. "excel"             : file Excel/CSV admin tải lên                 -> matching.excel_import

Cách chạy giống lượt quét so khớp (matching/runner.py):
- Luồng nền, request trả về ngay; app hỏi trạng thái qua GET /api/mod/data-jobs/.
- Chỉ một tác vụ dữ liệu chạy một lúc (JobState "data_job"); nhịp tim 15 giây ("data_job_beat");
  máy chủ khởi động lại thì sau ~90 giây tác vụ được coi là gián đoạn.
- Admin bấm Dừng: ghi cờ "data_job_cancel"; tiến trình crawler bị dừng, phần đã lấy được VẪN nằm trong file CSV
  (lần sau bấm lại sẽ bỏ qua các ID đã có) nhưng chưa được nhập vào CSDL.
- Crawler chạy bằng tiến trình Python riêng (cần Selenium + Chrome). Máy chủ chọn trình thông dịch có Selenium:
  biến môi trường CRAWLER_PYTHON, rồi Python đang chạy Django, rồi "python"/"py" trên PATH.
- Nhập là TĂNG DẦN (mã băm từng dòng): dòng giống hệt bỏ qua, chỉ dòng mới/đổi được ghi và so khớp lại.
  Nhập xong, các bài đăng đang mở được đánh dấu cần quét để tự tìm tới bản ghi mới (bấm "Quét nhanh").
"""
import io
import re
import logging
import os
import shutil
import subprocess
import sys
import threading
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import AuditLog, JobState, MartyrRecord, MatchItem

log = logging.getLogger(__name__)
KEY, BEAT_KEY, CANCEL_KEY = "data_job", "data_job_beat", "data_job_cancel"
BEAT_EVERY = 15
STALE_AFTER = timedelta(seconds=90)
ROOT = Path(settings.BASE_DIR).parent                     # thư mục dự án
CRAWLER_DIR = ROOT / "crawler"
DATA_DIR = ROOT / "crawl_data"
def upload_dir() -> Path:
    """Thư mục lưu file admin tải lên; đọc settings lúc gọi (để test đổi MEDIA_ROOT sang thư mục tạm)."""
    return Path(settings.MEDIA_ROOT) / "imports"

SOURCES = {
    "nguoiduado": {
        "label": "nguoiduado.vn – hồ sơ liệt sĩ theo đơn vị",
        "script": "crawl_nguoiduado.py", "csv": "nguoiduado_all.csv", "import": "import_nguoiduado",
        "args": ["--refresh"], "out_flag": "--out",
        "source": "nguoiduado.vn – Hồ sơ liệt sĩ theo đơn vị",
        "note": "Đọc lại các đơn vị có thêm liệt sĩ; thường 10–40 phút.",
    },
    "chinhsachquandoi": {
        "label": "chinhsachquandoi.gov.vn – cựu chiến binh cung cấp thông tin",
        "script": "crawl_lietsi.py", "csv": "lietsi_data.csv", "import": "import_lietsi_ccb",
        "args": ["--update", "--headless"], "out_flag": "--out",
        "source": "chinhsachquandoi.gov.vn – Cựu chiến binh cung cấp thông tin liệt sĩ",
        "note": "Duyệt ~970 trang danh sách, chỉ mở chi tiết bản ghi mới; thường 30–60 phút.",
    },
}
KINDS = {**{k: v["label"] for k, v in SOURCES.items()}, "excel": "File Excel/CSV do quản trị viên tải lên"}
_lock = threading.Lock()


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- trạng thái
def _state() -> dict:
    st = JobState.objects.filter(key=KEY).first()
    return dict(st.value) if st else {}


def _save(value: dict):
    JobState.objects.update_or_create(key=KEY, defaults={"value": value})


def _beat() -> dict:
    b = JobState.objects.filter(key=BEAT_KEY).first()
    return dict(b.value) if b else {}


def _fmt(v: str) -> str:
    return timezone.localtime(datetime.fromisoformat(v)).strftime("%H:%M %d/%m/%Y") if v else ""


def sources_info() -> list[dict]:
    """Mỗi nguồn: số bản ghi trong CSDL, lần nhập gần nhất, file CSV đang có."""
    out = []
    for kind, s in SOURCES.items():
        qs = MartyrRecord.objects.filter(source=s["source"])
        last = qs.order_by("-updated_at").values_list("updated_at", flat=True).first()
        csv_path = DATA_DIR / s["csv"]
        out.append({"kind": kind, "label": s["label"], "note": s["note"], "records": qs.count(),
                    "last_update": timezone.localtime(last).strftime("%H:%M %d/%m/%Y") if last else "",
                    "csv_exists": csv_path.exists()})
    return out


def status() -> dict:
    st = _state()
    if st.get("state") == "running":
        beat = _beat()
        last = beat.get("ts") if beat.get("run") == st.get("started_at") else None
        if timezone.now() - datetime.fromisoformat(last or st["started_at"]) > STALE_AFTER:
            st.update(state="failed", finished_at=timezone.now().isoformat(),
                      error="Tác vụ bị gián đoạn (máy chủ đã tắt hoặc khởi động lại). Dữ liệu đã cào vẫn nằm trong "
                            "file CSV; bấm lại để làm tiếp.")
            _save(st)
        elif beat.get("run") == st.get("started_at"):
            st["progress"] = beat.get("progress", "")
            st["log"] = beat.get("log", [])
        else:  # nhịp tim còn là của lần chạy trước: chưa có tiến độ, đừng hiện nhật ký cũ
            st["progress"], st["log"] = "Đang khởi động…", []
        if st.get("state") == "running":
            st["cancel_requested"] = JobState.objects.filter(key=CANCEL_KEY, value__run=st["started_at"]).exists()
    st.setdefault("state", "idle")
    st["started_display"], st["finished_display"] = _fmt(st.get("started_at", "")), _fmt(st.get("finished_at", ""))
    st["sources"] = sources_info()
    return st


def _heartbeat(run_id: str, info: dict, stop: threading.Event):
    close_old_connections()
    try:
        while not stop.wait(BEAT_EVERY):
            try:
                JobState.objects.update_or_create(key=BEAT_KEY, defaults={"value": {
                    "run": run_id, "ts": timezone.now().isoformat(), "progress": info.get("text", ""),
                    "log": list(info.get("log", []))[-15:]}})
            except Exception:
                log.warning("Không ghi được nhịp tim cập nhật dữ liệu", exc_info=True)
    finally:
        close_old_connections()


def _cancelled(run_id: str) -> bool:
    return JobState.objects.filter(key=CANCEL_KEY, value__run=run_id).exists()


# ---------------------------------------------------------------- crawler
def crawler_python() -> str:
    """Trình thông dịch có Selenium để chạy crawler."""
    import glob
    # Máy chủ thường chạy trong .venv (không có Selenium) và khi .venv đã kích hoạt thì cả "python" lẫn "py" đều
    # trỏ vào .venv. Nên thử thêm bản Python GỐC tạo ra .venv và các chỗ cài Python thường gặp trên Windows.
    base = os.path.join(sys.base_prefix, "python.exe" if os.name == "nt" else "bin/python3")
    installed = sorted(glob.glob(r"C:\Python3*\python.exe") + glob.glob(
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python3*\python.exe")), reverse=True)
    candidates = [os.environ.get("CRAWLER_PYTHON", ""), sys.executable, base, shutil.which("python") or "",
                  shutil.which("py") or "", *installed]
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}  # để "py" không bị kéo về .venv
    for py in dict.fromkeys(c for c in candidates if c and (os.path.isabs(c) is False or os.path.exists(c))):
        try:
            r = subprocess.run([py, "-c", "import selenium"], capture_output=True, timeout=30, env=env)
            if r.returncode == 0:
                return py
        except (OSError, subprocess.TimeoutExpired):
            continue
    raise RuntimeError("Không tìm thấy Python có cài Selenium để chạy crawler. Cài: pip install selenium "
                       "(và Google Chrome), hoặc đặt biến môi trường CRAWLER_PYTHON.")


def _run_crawler(kind: str, run_id: str, info: dict, max_pages: int | None):
    s = SOURCES[kind]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [crawler_python(), "-u", str(CRAWLER_DIR / s["script"]), *s["args"], s["out_flag"], str(DATA_DIR / s["csv"])]
    if max_pages:
        cmd += ["--max-pages", str(max_pages)]
    info["text"] = "Đang mở trình duyệt…"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    proc = subprocess.Popen(cmd, cwd=CRAWLER_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                            text=True, encoding="utf-8", errors="replace",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def watch_cancel():  # dừng tiến trình khi admin bấm Dừng (kể cả lúc crawler im lặng lâu)
        try:
            while proc.poll() is None:
                try:
                    if _cancelled(run_id):
                        proc.terminate()
                        return
                except Exception:  # CSDL bận: kiểm tra lại ở vòng sau
                    pass
                threading.Event().wait(3)
        finally:
            close_old_connections()
    threading.Thread(target=watch_cancel, daemon=True).start()

    for line in proc.stdout:
        line = line.rstrip()
        if not line:
            continue
        info["log"].append(line[:300])
        if line.startswith(("TIẾN ĐỘ", "[", "  ", "KẾT QUẢ")) or "trang" in line:
            info["text"] = "Cào dữ liệu: " + line.strip()[:200]
    code = proc.wait()
    if _cancelled(run_id):
        raise Cancelled()
    if code != 0:
        tail = " | ".join(list(info["log"])[-3:])
        raise RuntimeError(f"Crawler dừng với mã lỗi {code}: {tail[:400]}")
    result = next((x for x in reversed(info["log"]) if x.startswith("KẾT QUẢ")), "")
    return re.sub(r"\s+vào\s+\S.*$", "", result).replace("KẾT QUẢ: ", "Cào: ")


def _import_csv(kind: str, info: dict) -> dict:
    s = SOURCES[kind]
    info["text"] = "Nhập vào cơ sở dữ liệu (tăng dần)…"
    out = io.StringIO()
    call_command(s["import"], str(DATA_DIR / s["csv"]), stdout=out, no_color=True)
    lines = [x for x in out.getvalue().splitlines() if x.strip()]
    info["log"].extend(lines[-5:])
    return {"summary": lines[-1] if lines else ""}


def _after_import():
    """Bài đăng đang mở tự tìm tới bản ghi mới ở lượt quét kế tiếp."""
    return MatchItem.objects.exclude(kind=MatchItem.Kind.RECORD).filter(active=True).update(dirty=True)


# ---------------------------------------------------------------- luồng chính
def _work(kind: str, params: dict, user_id: int | None, run_id: str):
    close_old_connections()
    info, stop = {"text": "", "log": deque(maxlen=200)}, threading.Event()
    threading.Thread(target=_heartbeat, args=(run_id, info, stop), daemon=True).start()
    try:
        result = {}
        before = MartyrRecord.objects.count()
        started = timezone.now()
        if kind in SOURCES:
            result["crawl"] = _run_crawler(kind, run_id, info, params.get("max_pages"))
            if _cancelled(run_id):
                raise Cancelled()
            result.update(_import_csv(kind, info))
        else:  # excel
            from .excel_import import import_file
            path = Path(params["path"])
            info["text"] = f"Nhập file {path.name}…"
            res = import_file(path.read_bytes(), params.get("filename", path.name), params["source"], dry_run=False,
                              sheet=params.get("sheet") or None, log=lambda m: info.__setitem__("text", "Nhập: " + m))
            result["summary"] = (f"{res.rows_ok}/{res.rows_total} dòng hợp lệ; thêm {res.sync.get('new', 0)}, "
                                 f"cập nhật {res.sync.get('changed', 0)}, giữ nguyên {res.sync.get('unchanged', 0)}")
            result["warnings"] = res.warnings[:20]
        result["new_records"] = MartyrRecord.objects.count() - before
        result["changed_records"] = MartyrRecord.objects.filter(updated_at__gte=started).count() - result["new_records"]
        # Có bản ghi mới/đổi thì bài đăng đang mở mới cần tìm lại ứng viên
        changed = result["new_records"] + result["changed_records"]
        result["posts_to_rescan"] = _after_import() if changed else 0
        st = _state()
        st.update(state="done", finished_at=timezone.now().isoformat(), result=result, error="",
                  log=list(info["log"])[-15:])
        _save(st)
        AuditLog.objects.create(actor_id=user_id, action="data_update", target_type="jobstate", target_id=0,
                                detail={"kind": kind, **{k: v for k, v in result.items() if k != "warnings"}})
    except Cancelled:
        st = _state()
        st.update(state="cancelled", finished_at=timezone.now().isoformat(), log=list(info["log"])[-15:],
                  error="Đã dừng theo yêu cầu. Bản ghi đã cào vẫn nằm trong file CSV (lần sau sẽ bỏ qua), "
                        "nhưng CHƯA được nhập vào cơ sở dữ liệu.")
        _save(st)
    except Exception as e:
        log.exception("Cập nhật dữ liệu thất bại")
        st = _state()
        st.update(state="failed", finished_at=timezone.now().isoformat(), error=str(e)[:600],
                  log=list(info["log"])[-15:])
        _save(st)
    finally:
        stop.set()
        JobState.objects.filter(key=CANCEL_KEY).delete()
        close_old_connections()


def start(user, kind: str, params: dict | None = None) -> tuple[bool, dict]:
    if kind not in KINDS:
        raise ValueError("Loại cập nhật không hợp lệ.")
    params = params or {}
    with _lock, transaction.atomic():
        st = status()
        if st["state"] == "running":
            return False, st
        st = {"state": "running", "kind": kind, "kind_label": KINDS[kind], "by": getattr(user, "email", ""),
              "started_at": timezone.now().isoformat(), "finished_at": "", "result": {}, "error": "",
              "params": {k: v for k, v in params.items() if k != "path"}}
        _save(st)
    args = (kind, params, getattr(user, "pk", None), st["started_at"])
    if getattr(settings, "DATA_JOB_SYNC", False):  # dùng trong test
        _work(*args)
    else:
        threading.Thread(target=_work, args=args, daemon=True).start()
    return True, status()


def cancel(user) -> dict:
    st = _state()
    if st.get("state") == "running":
        JobState.objects.update_or_create(key=CANCEL_KEY, defaults={"value": {
            "run": st["started_at"], "by": getattr(user, "email", "")}})
    return status()


def save_upload(f) -> Path:
    """Lưu file admin tải lên vào media/imports/ (ngoài git) để luồng nền đọc."""
    d = upload_dir()
    d.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in Path(f.name).name)[-80:]
    path = d / f"{timezone.now():%Y%m%d-%H%M%S}_{safe}"
    with path.open("wb") as out:
        for chunk in f.chunks():
            out.write(chunk)
    return path
