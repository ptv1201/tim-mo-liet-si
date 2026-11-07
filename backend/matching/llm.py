"""Gọi DeepSeek (API tương thích OpenAI). Không có DEEPSEEK_API_KEY thì tắt hoàn toàn.

Prompt hệ thống giữ cố định ở đầu tin nhắn để tận dụng giá cache của DeepSeek.
"""
import json
import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)


def enabled() -> bool:
    return bool(settings.DEEPSEEK.get("API_KEY"))


def chat_json(system_prompt: str, user_text: str) -> dict | list | None:
    if not enabled():
        return None
    cfg = settings.DEEPSEEK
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
            "temperature": 0,
            "max_tokens": 600,
        },
        timeout=cfg["TIMEOUT"],
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        log.warning("LLM trả về JSON không hợp lệ: %s", content[:200])
        return None
