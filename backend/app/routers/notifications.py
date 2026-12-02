from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import Notification, SellerOrder, User
from ..security import get_current_user, user_from_token
from ..serializers import iso
from ..services import orders as order_svc
from ..services.realtime import hub

router = APIRouter(tags=["notifications & realtime"])


@router.get("/notifications")
def list_notifications(unread_only: bool = False, page: int = Query(1, ge=1), size: int = Query(30, le=100),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).offset((page - 1) * size).limit(size)).all()
    unread = db.scalar(select(func.count()).where(Notification.user_id == user.id, Notification.is_read.is_(False)))
    return {"unread": unread, "items": [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body,
                                         "link": n.link, "is_read": n.is_read, "created_at": iso(n.created_at)}
                                        for n in rows]}


@router.post("/notifications/{nid}/read")
def mark_read(nid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Not found")
    n.is_read = True
    db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def mark_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id).values(is_read=True))
    db.commit()
    return {"ok": True}


def _ws_user(token: str) -> User | None:
    db = SessionLocal()
    try:
        return user_from_token(db, token)
    except HTTPException:
        return None
    finally:
        db.close()


@router.websocket("/ws")
async def ws_user(ws: WebSocket, token: str):
    """Personal channel: notifications + order status pushes."""
    user = _ws_user(token)
    if not user:
        await ws.close(code=4401)
        return
    await ws.accept()
    channel = f"user:{user.id}"
    await hub.connect(channel, ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the client
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(channel, ws)


@router.websocket("/ws/track/{suborder_id}")
async def ws_track(ws: WebSocket, suborder_id: int, token: str):
    """Live agent location for one delivery — only parties to the order may subscribe."""
    user = _ws_user(token)
    if not user:
        await ws.close(code=4401)
        return
    db = SessionLocal()
    try:
        s = db.get(SellerOrder, suborder_id)
        allowed = s is not None and order_svc.can_view_order(user, s.order)
    finally:
        db.close()
    if not allowed:
        await ws.close(code=4403)
        return
    await ws.accept()
    channel = f"track:{suborder_id}"
    await hub.connect(channel, ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(channel, ws)
