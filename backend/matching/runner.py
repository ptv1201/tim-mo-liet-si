"""Chạy quét so khớp THEO YÊU CẦU (quản trị viên bấm nút), thay cho worker quét định kỳ.

- Chạy trong một luồng nền để request trả về ngay; app hỏi trạng thái qua /api/mod/matching/.
- Chỉ một lượt quét chạy tại một thời điểm (khóa trong JobState "manual_run").
- Luồng quét ghi "nhịp tim" mỗi 15 giây (JobState "manual_run_beat"). Máy chủ tắt/khởi động lại thì nhịp tim
  ngừng, sau ~90 giây lượt quét được coi là đã gián đoạn và nút quét mở lại.
- Admin bấm Dừng: ghi cờ "manual_run_cancel"; vòng quét kiểm tra cờ định kỳ và dừng an toàn (phần đã quét được giữ).
- Hai chế độ: "quick" chỉ xử lý nội dung mới/vừa sửa; "deep" quét lại mọi mục còn mở với ngưỡng thấp hơn
  (cặp đã tính vẫn được dùng lại nên không tốn thêm lời gọi LLM).
"""
import logging
import threading
from datetime import datetime, timedelta

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Q
from django.utils import timezone

from . import pipeline
from .models import AuditLog, Extraction, JobState, MartyrRecord, MatchItem, SourceType

log = logging.getLogger(__name__)
KEY = "manual_run"
BEAT_KEY = "manual_run_beat"
CANCEL_KEY = "manual_run_cancel"
BEAT_EVERY = 15                      # giây
STALE_AFTER = timedelta(seconds=90)  # không có nhịp tim quá lâu = luồng quét đã chết (VD máy chủ khởi động lại)
STAGES = {"images": "Đọc ảnh bài đăng (AI)", "records": "Dựng khóa bản ghi nguồn", "match": "So khớp"}
MODES = {"quick": "Quét nhanh (nội dung mới/sửa)", "deep": "Quét kỹ (mọi mục còn mở, ngưỡng thấp hơn)"}
_lock = threading.Lock()


def _state() -> dict:
    st = JobState.objects.filter(key=KEY).first()
    return dict(st.value) if st else {}


def _save(value: dict):
    JobState.objects.update_or_create(key=KEY, defaults={"value": value})


def pending_work() -> dict:
    """Ước lượng việc chờ quét, để admin biết có nên bấm không."""
    since = pipeline._watermark("extract")
    from community.models import Comment, Post
    posts = Post.objects.filter(Q(updated_at__gte=since) | ~Q(pk__in=Extraction.objects.filter(
        source_type=SourceType.POST).values("source_id"))).count()
    comments = Comment.objects.filter(updated_at__gte=since).count()
    records = MartyrRecord.objects.filter(Q(updated_at__gte=pipeline._watermark("records")) | Q(match_item__isnull=True)).count()
    dirty = MatchItem.objects.filter(dirty=True, active=True).count()
    return {"posts": posts, "comments": comments, "records": records, "dirty_items": dirty,
            "total": posts + comments + records + dirty}


class Cancelled(Exception):
    pass


def _beat() -> dict:
    b = JobState.objects.filter(key=BEAT_KEY).first()
    return dict(b.value) if b else {}


def status() -> dict:
    st = _state()
    if st.get("state") == "running":
        beat = _beat()
        last = beat.get("ts") if beat.get("run") == st.get("started_at") else None
        last = datetime.fromisoformat(last or st["started_at"])
        if timezone.now() - last > STALE_AFTER:
            st.update(state="failed", finished_at=timezone.now().isoformat(),
                      error="Lượt quét bị gián đoạn (máy chủ đã tắt hoặc khởi động lại). Phần đã quét được giữ; "
                            "bấm quét lại để làm tiếp.")
            _save(st)
        else:
            st["progress"] = beat.get("progress", "")
            st["cancel_requested"] = JobState.objects.filter(key=CANCEL_KEY, value__run=st["started_at"]).exists()
    st.setdefault("state", "idle")
    # Giờ hiển thị theo múi giờ của hệ thống (Asia/Ho_Chi_Minh), VD "07:12 19/11/2026"
    for k in ("started_at", "finished_at"):
        v = st.get(k)
        st[k.replace("_at", "_display")] = (
            timezone.localtime(datetime.fromisoformat(v)).strftime("%H:%M %d/%m/%Y") if v else "")
    st["pending"] = pending_work()
    return st


def _heartbeat(run_id: str, info: dict, stop: threading.Event):
    """Luồng phụ: ghi nhịp tim + tiến độ mỗi BEAT_EVERY giây cho tới khi lượt quét kết thúc."""
    close_old_connections()
    try:
        while not stop.wait(BEAT_EVERY):
            try:
                JobState.objects.update_or_create(key=BEAT_KEY, defaults={"value": {
                    "run": run_id, "ts": timezone.now().isoformat(), "progress": info.get("text", "")}})
            except Exception:  # CSDL bận (SQLite): bỏ qua một nhịp
                log.warning("Không ghi được nhịp tim quét so khớp", exc_info=True)
    finally:
        close_old_connections()


def _work(mode: str, user_id: int | None, run_id: str):
    close_old_connections()
    info, stop = {}, threading.Event()
    beat = threading.Thread(target=_heartbeat, args=(run_id, info, stop), daemon=True)
    beat.start()

    def progress(stage: str, n: int):
        info["text"] = f"{STAGES.get(stage, stage)}: {n:,} mục"
        if JobState.objects.filter(key=CANCEL_KEY, value__run=run_id).exists():
            raise Cancelled()

    try:
        stats = pipeline.run(nightly=(mode == "deep"), progress=progress)
        st = _state()
        st.update(state="done", finished_at=timezone.now().isoformat(), stats=stats, error="")
        _save(st)
        AuditLog.objects.create(actor_id=user_id, action="matching_run", target_type="jobstate", target_id=0,
                                detail={"mode": mode, "stats": stats})
    except Cancelled:
        st = _state()
        st.update(state="cancelled", finished_at=timezone.now().isoformat(),
                  error=f"Đã dừng theo yêu cầu ({info.get('text', '')}). Phần đã quét được giữ.")
        _save(st)
    except Exception as e:  # ghi lại lỗi để admin thấy trên app
        log.exception("Quét so khớp thất bại")
        st = _state()
        st.update(state="failed", finished_at=timezone.now().isoformat(), error=str(e)[:500])
        _save(st)
    finally:
        stop.set()
        JobState.objects.filter(key=CANCEL_KEY).delete()
        close_old_connections()


def cancel(user) -> dict:
    """Yêu cầu dừng lượt quét đang chạy (luồng quét tự dừng ở lần kiểm tra kế tiếp, thường vài giây)."""
    st = _state()
    if st.get("state") == "running":
        JobState.objects.update_or_create(key=CANCEL_KEY, defaults={"value": {
            "run": st["started_at"], "by": getattr(user, "email", "")}})
    return status()


def start(user, mode: str = "quick") -> tuple[bool, dict]:
    """Bắt đầu một lượt quét. Trả về (đã_bắt_đầu, trạng_thái). Không bắt đầu nếu đang có lượt khác chạy."""
    if mode not in MODES:
        mode = "quick"
    with _lock, transaction.atomic():
        st = status()
        if st["state"] == "running":
            return False, st
        st = {"state": "running", "mode": mode, "mode_label": MODES[mode], "by": getattr(user, "email", ""),
              "started_at": timezone.now().isoformat(), "finished_at": "", "stats": {}, "error": ""}
        _save(st)
    args = (mode, getattr(user, "pk", None), st["started_at"])
    if getattr(settings, "MATCHING_RUN_SYNC", False):  # dùng trong test
        _work(*args)
    else:
        threading.Thread(target=_work, args=args, daemon=True).start()
    return True, status()

