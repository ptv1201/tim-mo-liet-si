"""Tạo thông báo trong DB và đẩy qua Firebase Cloud Messaging (nếu đã cấu hình).

Không cấu hình FCM_CREDENTIALS_FILE thì chỉ lưu DB; app sẽ lấy qua API /api/notifications/.
"""
import json
import logging

import requests
from django.conf import settings

from .models import Block, Notification

log = logging.getLogger(__name__)
_FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


def _fcm_session():
    path = settings.FCM_CREDENTIALS_FILE
    if not path:
        return None, None
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
    except ImportError:
        log.warning("Chưa cài google-auth; bỏ qua FCM")
        return None, None
    creds = service_account.Credentials.from_service_account_file(path, scopes=[_FCM_SCOPE])
    with open(path, encoding="utf-8") as f:
        project_id = json.load(f)["project_id"]
    return AuthorizedSession(creds), project_id


def push(notification: Notification) -> bool:
    profile = getattr(notification.user, "profile", None)
    token = getattr(profile, "fcm_token", "")
    if not token:
        return False
    session, project_id = _fcm_session()
    if session is None:
        return False
    msg = {
        "message": {
            "token": token,
            "notification": {"title": notification.title, "body": notification.body[:200]},
            "data": {k: str(v) for k, v in {**notification.data, "kind": notification.kind, "id": notification.pk}.items()},
        }
    }
    try:
        r = session.post(f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send", json=msg, timeout=10)
        r.raise_for_status()
    except requests.RequestException:
        log.exception("FCM push failed for notification %s", notification.pk)
        return False
    Notification.objects.filter(pk=notification.pk).update(pushed=True)
    return True


def notify(user, kind: str, title: str, body: str = "", actor=None, **data) -> Notification | None:
    if user is None or (actor is not None and actor.pk == user.pk):
        return None
    if actor is not None and Block.objects.filter(blocker=user, blocked=actor).exists():
        return None
    n = Notification.objects.create(user=user, kind=kind, title=title, body=body, data=data)
    push(n)
    return n


def notify_moderators_new_post(post, title: str = "Bài mới chờ kiểm duyệt") -> int:
    """Báo cho kiểm duyệt viên có bài mới (hoặc vừa sửa) chờ duyệt (kiểm duyệt trước khi vào kho tìm kiếm)."""
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    from .roles import ADMIN_GROUP, MODERATOR_GROUP

    mods = get_user_model().objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(groups__name__in=[MODERATOR_GROUP, ADMIN_GROUP])
    ).distinct()
    n = 0
    for m in mods:
        if m.pk == post.author_id:
            continue
        notify(m, Notification.Kind.SYSTEM, title, post.title[:150],
               post_id=post.pk, review=True)
        n += 1
    return n
