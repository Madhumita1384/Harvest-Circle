"""WebSocket hub for real-time notifications and live delivery tracking.

Channels:
  user:<id>          personal notifications / order status pushes
  track:<suborder>   live agent location for one active delivery

Route handlers are synchronous (run in a worker thread), so publishing is thread-safe and happens only
after the DB transaction commits (see `queue_push` + the after_commit hook).
"""
import asyncio
import json
import logging
from collections import defaultdict

from fastapi import WebSocket
from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger("harvestcircle.realtime")


class Hub:
    def __init__(self) -> None:
        self.channels: dict[str, set[WebSocket]] = defaultdict(set)
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, channel: str, ws: WebSocket) -> None:
        self.channels[channel].add(ws)

    def disconnect(self, channel: str, ws: WebSocket) -> None:
        self.channels[channel].discard(ws)

    async def _send(self, channel: str, message: dict) -> None:
        dead = []
        for ws in list(self.channels.get(channel, ())):
            try:
                await ws.send_text(json.dumps(message, default=str))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(channel, ws)

    def publish(self, channel: str, message: dict) -> None:
        if not self.loop or not self.channels.get(channel):
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self.loop:
            self.loop.create_task(self._send(channel, message))
        else:
            asyncio.run_coroutine_threadsafe(self._send(channel, message), self.loop)


hub = Hub()


def queue_push(db: Session, channel: str, message: dict) -> None:
    db.info.setdefault("pending_pushes", []).append((channel, message))


@event.listens_for(Session, "after_commit")
def _flush_pushes(session: Session) -> None:
    for channel, message in session.info.pop("pending_pushes", []):
        try:
            hub.publish(channel, message)
        except Exception as exc:  # never break a committed transaction because of a socket
            log.warning("push failed: %s", exc)


@event.listens_for(Session, "after_rollback")
def _drop_pushes(session: Session) -> None:
    session.info.pop("pending_pushes", None)
