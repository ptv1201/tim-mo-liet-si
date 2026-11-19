"""Chạy quét so khớp THEO YÊU CẦU (quản trị viên bấm nút), thay cho worker quét định kỳ.

- Chạy trong một luồng nền để request trả về ngay; app hỏi trạng thái qua /api/mod/matching/.
- Chỉ một lượt quét chạy tại một thời điểm (khóa trong JobState "manual_run").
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
STALE_AFTER = timedelta(hours=2)  # lượt quét "đang chạy" quá lâu coi như đã chết (VD máy chủ khởi động lại)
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


def status() -> dict:
    st = _state()
    if st.get("state") == "running":
        started = datetime.fromisoformat(st["started_at"])
        if timezone.now() - started > STALE_AFTER:
            st.update(state="failed", error="Lượt quét bị gián đoạn (máy chủ khởi động lại?)")
            _save(st)
    st.setdefault("state", "idle")
    # Giờ hiển thị theo múi giờ của hệ thống (Asia/Ho_Chi_Minh), VD "07:12 19/11/2026"
    for k in ("started_at", "finished_at"):
        v = st.get(k)
        st[k.replace("_at", "_display")] = (
            timezone.localtime(datetime.fromisoformat(v)).strftime("%H:%M %d/%m/%Y") if v else "")
    st["pending"] = pending_work()
    return st


def _work(mode: str, user_id: int | None):
    close_old_connections()
    try:
        stats = pipeline.run(nightly=(mode == "deep"))
        st = _state()
        st.update(state="done", finished_at=timezone.now().isoformat(), stats=stats, error="")
        _save(st)
        AuditLog.objects.create(actor_id=user_id, action="matching_run", target_type="jobstate", target_id=0,
                                detail={"mode": mode, "stats": stats})
    except Exception as e:  # ghi lại lỗi để admin thấy trên app
        log.exception("Quét so khớp thất bại")
        st = _state()
        st.update(state="failed", finished_at=timezone.now().isoformat(), error=str(e)[:500])
        _save(st)
    finally:
        close_old_connections()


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
    if getattr(settings, "MATCHING_RUN_SYNC", False):  # dùng trong test
        _work(mode, getattr(user, "pk", None))
    else:
        threading.Thread(target=_work, args=(mode, getattr(user, "pk", None)), daemon=True).start()
    return True, status()

