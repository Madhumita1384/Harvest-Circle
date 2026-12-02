import time as _time
from collections import defaultdict, deque
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import ConsumerAddress, User

IST = timedelta(hours=5, minutes=30)


def ist_to_utc(d: date, t: time | None, default: time = time(20, 0)) -> datetime:
    """Combine a local (IST) date + time into a naive UTC datetime."""
    return datetime.combine(d, t or default) - IST


def today_ist() -> date:
    return (datetime.utcnow() + IST).date()


def paginate(db: Session, stmt, page: int, size: int, mapper) -> dict:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.scalars(stmt.offset((page - 1) * size).limit(size)).all()
    return {"items": [mapper(r) for r in rows], "total": total, "page": page, "size": size}


def resolve_target(db: Session, user: User, target) -> tuple[str, float, float, str | None]:
    """Resolve a DeliveryTarget into (address, lat, lng, neighbourhood)."""
    if target.address_id is not None:
        a = db.get(ConsumerAddress, target.address_id)
        if not a or a.user_id != user.id:
            raise HTTPException(404, "Address not found")
        return a.address_line, a.lat, a.lng, a.neighbourhood
    return target.address_line, target.lat, target.lng, None


class RateLimiter:
    """Small in-memory sliding-window limiter (per process). Use Redis-backed limiting when scaling out."""

    def __init__(self, limit: int, window_s: int):
        self.limit, self.window = limit, window_s
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = _time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            raise HTTPException(429, "Too many attempts. Please wait a minute and try again.")
        q.append(now)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
