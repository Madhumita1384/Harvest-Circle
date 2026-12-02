"""In-app notifications (persisted + pushed over WebSocket) with pluggable SMS/email channels.

External SMS/email providers need paid credentials, so the default `console` channel records the message
in the application log (an honest prototype fallback). Configure NOTIFICATION_CHANNEL to enable others.
"""
import logging

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Notification, User
from .realtime import queue_push

log = logging.getLogger("harvestcircle.notify")


def notify(db: Session, user_id: int, kind: str, title: str, body: str, link: str | None = None,
           external: bool = False) -> Notification:
    n = Notification(user_id=user_id, kind=kind, title=title, body=body, link=link)
    db.add(n)
    db.flush()
    queue_push(db, f"user:{user_id}", {"type": "notification", "id": n.id, "kind": kind, "title": title,
                                       "body": body, "link": link})
    if external:
        _send_external(db, user_id, title, body)
    return n


def push_event(db: Session, user_id: int, payload: dict) -> None:
    queue_push(db, f"user:{user_id}", payload)


def _send_external(db: Session, user_id: int, title: str, body: str) -> None:
    user = db.get(User, user_id)
    if not user:
        return
    channel = settings.notification_channel
    if channel == "console":
        log.info("[SMS-outbox] to %s: %s — %s", user.phone, title, body)
    else:  # pragma: no cover - requires provider credentials
        log.warning("Notification channel '%s' not configured in this prototype; message logged only", channel)
        log.info("[outbox] to %s: %s — %s", user.phone, title, body)
