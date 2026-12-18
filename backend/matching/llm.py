"""Gọi DeepSeek (API tương thích OpenAI). Không có DEEPSEEK_API_KEY thì tắt hoàn toàn (không tốn phí).

- Model mặc định "deepseek-flash" (rẻ nhất; tên cũ "deepseek-chat" không còn trong danh sách model).
- Tắt chế độ suy nghĩ (thinking) để không trả tiền cho token suy luận không cần thiết.
- Prompt hệ thống giữ CỐ ĐỊNH ở đầu tin nhắn để phần đó được tính giá "cache hit" (rẻ hơn ~50 lần).
- Chế độ JSON (response_format=json_object): DeepSeek có thể trả nội dung rỗng nếu không tạo được JSON hợp lệ,
  nên gọi lại tối đa 1 lần.
- Mỗi lần gọi được đếm vào JobState "llm_usage" (số lần, token vào/ra) để quản trị viên theo dõi chi phí.
"""
import json
import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)


def enabled() -> bool:
    return bool(settings.DEEPSEEK.get("API_KEY"))


def _record_usage(usage: dict, purpose: str):
    """Cộng dồn số lần gọi và token theo mục đích (trích xuất / xếp hạng lại)."""
    try:
        from .models import JobState
        st, _ = JobState.objects.get_or_create(key="llm_usage", defaults={"value": {}})
        v = st.value
        row = v.setdefault(purpose, {"calls": 0, "prompt_tokens": 0, "cache_hit_tokens": 0, "completion_tokens": 0})
        row["calls"] += 1
        row["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
        row["cache_hit_tokens"] += int(usage.get("prompt_cache_hit_tokens") or 0)
        row["completion_tokens"] += int(usage.get("completion_tokens") or 0)
        st.value = v
        st.save(update_fields=["value", "updated_at"])
    except Exception:  # thống kê không được làm hỏng luồng chính
        log.exception("Không ghi được thống kê LLM")


def chat_json(system_prompt: str, user_text: str, purpose: str = "extract") -> dict | list | None:
    if not enabled():
        return None
    cfg = settings.DEEPSEEK
    for attempt in range(2):
        resp = requests.post(
            cfg["BASE_URL"].rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {cfg['API_KEY']}", "Content-Type": "application/json"},
            json={
                "model": cfg["MODEL"],
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_text},
                ],
                "response_format": {"type": "json_object"},
                # Tắt chế độ suy nghĩ (mặc định BẬT trên deepseek-flash): việc trích JSON không cần suy luận dài,
                # mà token suy luận bị tính như token đầu ra (loại đắt nhất) và có thể ăn hết max_tokens,
                # khiến phần trả lời rỗng. Tài liệu: api-docs.deepseek.com/guides/thinking_mode
                "thinking": {"type": "disabled"},
                "temperature": 0,
                "max_tokens": 600,
            },
            timeout=cfg["TIMEOUT"],
        )
        resp.raise_for_status()
        body = resp.json()
        _record_usage(body.get("usage") or {}, purpose)
        content = (body["choices"][0]["message"].get("content") or "").strip()
        if not content:
            continue  # JSON mode trả rỗng -> thử lại một lần
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            log.warning("LLM trả về JSON không hợp lệ: %s", content[:200])
            return None
    return None


def chat_json_image(system_prompt: str, user_text: str, image: bytes, mime: str = "image/jpeg",
                    purpose: str = "vision", max_tokens: int = 5000) -> dict | None:
    """Gửi MỘT ảnh kèm câu hỏi cho deepseek-flash (model này đọc được ảnh), nhận về JSON.

    Ảnh gửi ở độ phân giải gốc (detail "original"): thu nhỏ về 512px thì chữ trên giấy tờ không đọc được.
    Mỗi ảnh tính tối đa ~1.024 token đầu vào. max_tokens lớn hơn lời gọi chữ vì ảnh danh sách mộ có nhiều người.
    """
    if not enabled():
        return None
    import base64
    cfg = settings.DEEPSEEK
    data_url = f"data:{mime};base64," + base64.b64encode(image).decode()
    resp = requests.post(
        cfg["BASE_URL"].rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {cfg['API_KEY']}", "Content-Type": "application/json"},
        json={
            "model": cfg["MODEL"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    {"type": "text", "text": user_text},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "original"}},
                ]},
            ],
            "response_format": {"type": "json_object"},
            "thinking": {"type": "disabled"},
            "temperature": 0,
            "max_tokens": max_tokens,
        },
        timeout=max(cfg["TIMEOUT"], 120),
    )
    resp.raise_for_status()
    body = resp.json()
    _record_usage(body.get("usage") or {}, purpose)
    content = (body["choices"][0]["message"].get("content") or "").strip()
    try:
        return json.loads(content) if content else None
    except json.JSONDecodeError:
        log.warning("LLM (ảnh) trả về JSON không hợp lệ: %s", content[:200])
        return None
