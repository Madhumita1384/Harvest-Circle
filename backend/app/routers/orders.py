import hmac
import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Order, OrderStatusEvent, SellerOrder, User
from ..schemas import ConfirmIn, OTPIn, ReasonIn
from ..security import get_current_user, require_consumer, require_farmer
from ..serializers import order_out, suborder_out
from ..services import orders as order_svc
from ..services.geo import eta_minutes, haversine_km
from ..services.notifications import notify

router = APIRouter(tags=["orders"])


def _events(db: Session, order: Order, viewer: User):
    stmt = select(OrderStatusEvent).where(OrderStatusEvent.order_id == order.id).order_by(OrderStatusEvent.id)
    rows = db.scalars(stmt).all()
    if viewer.role.value == "farmer":
        mine = {s.id for s in order.suborders if s.farmer_id == viewer.id}
        rows = [e for e in rows if e.suborder_id in mine]
    return rows


@router.get("/orders")
def my_orders(status: str | None = None, page: int = Query(1, ge=1), size: int = Query(20, le=100),
              user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    stmt = select(Order).where(Order.consumer_id == user.id)
    if status == "active":
        stmt = stmt.where(Order.status.notin_(["delivered", "cancelled"]))
    elif status:
        stmt = stmt.where(Order.status == status)
    stmt = stmt.order_by(Order.created_at.desc())
    total = len(db.scalars(stmt).all())
    rows = db.scalars(stmt.offset((page - 1) * size).limit(size)).all()
    return {"items": [order_out(o, user) for o in rows], "total": total, "page": page, "size": size}


@router.get("/orders/{order_id}")
def order_detail(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o or not order_svc.can_view_order(user, o):
        raise HTTPException(404, "Order not found")
    return order_out(o, user, events=_events(db, o, user))


@router.post("/orders/{order_id}/suborders/{sub_id}/cancel")
def consumer_cancel(order_id: int, sub_id: int, data: ReasonIn, user: User = Depends(require_consumer),
                    db: Session = Depends(get_db)):
    s = db.get(SellerOrder, sub_id)
    if not s or s.order_id != order_id or s.order.consumer_id != user.id:
        raise HTTPException(404, "Order not found")
    if s.status not in ("farmer_confirmation_pending", "confirmed", "agent_assigned", "farmer_declined"):
        raise HTTPException(409, "Order can no longer be cancelled — raise a complaint instead")
    if s.status == "farmer_declined":
        raise HTTPException(409, "Already closed by the farmer")
    order_svc.cancel_suborder(db, s, user, f"Cancelled by consumer: {data.reason}")
    db.commit()
    return order_out(s.order, user)


@router.get("/orders/{order_id}/tracking/{sub_id}")
def tracking(order_id: int, sub_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(SellerOrder, sub_id)
    if not s or s.order_id != order_id or not order_svc.can_view_order(user, s.order):
        raise HTTPException(404, "Order not found")
    a = s.assignment
    d = {"status": s.status, "pickup": {"lat": s.farmer.lat, "lng": s.farmer.lng, "label": s.farmer.village},
         "dropoff": {"lat": s.order.delivery_lat, "lng": s.order.delivery_lng}, "agent": None}
    if user.role.value == "farmer":
        d["dropoff"] = None  # farmer does not need the consumer's exact location
    if a and a.agent_id and a.tracking_active and a.last_lat is not None:
        target = (a.pickup_lat, a.pickup_lng) if a.status == "accepted" else (a.drop_lat, a.drop_lng)
        rem = haversine_km(a.last_lat, a.last_lng, *target)
        d["agent"] = {"lat": a.last_lat, "lng": a.last_lng, "at": a.last_location_at.isoformat() + "Z",
                      "phase": "to_pickup" if a.status == "accepted" else "to_customer",
                      "remaining_km": round(rem, 2), "eta_min": eta_minutes(rem), "name": a.agent.name}
    d["tracking_active"] = bool(a and a.tracking_active)
    return d


# ---------------- farmer ----------------
@router.get("/farmer/orders")
def farmer_orders(status: str | None = None, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    stmt = select(SellerOrder).where(SellerOrder.farmer_id == user.id)
    if status == "active":
        stmt = stmt.where(SellerOrder.status.notin_(["delivered", "cancelled", "farmer_declined"]))
    elif status:
        stmt = stmt.where(SellerOrder.status == status)
    return [suborder_out(s, user) for s in db.scalars(stmt.order_by(SellerOrder.created_at.desc()))]


def _farmer_sub(db: Session, sub_id: int, user: User) -> SellerOrder:
    s = db.get(SellerOrder, sub_id)
    if not s or s.farmer_id != user.id:
        raise HTTPException(404, "Order not found")
    return s


@router.get("/farmer/orders/{sub_id}")
def farmer_order(sub_id: int, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    s = _farmer_sub(db, sub_id, user)
    d = suborder_out(s, user)
    d["events"] = [{"from": e.from_status, "to": e.to_status, "note": e.note, "at": e.created_at.isoformat() + "Z",
                    "actor_role": e.actor_role} for e in _events(db, s.order, user) if e.suborder_id == s.id]
    return d


@router.post("/farmer/orders/{sub_id}/confirm")
def farmer_confirm(sub_id: int, data: ConfirmIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    s = _farmer_sub(db, sub_id, user)
    order_svc.farmer_confirm(db, s, user, data.batch_id)
    db.commit()
    return suborder_out(s, user)


@router.post("/farmer/orders/{sub_id}/decline")
def farmer_decline(sub_id: int, data: ReasonIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    s = _farmer_sub(db, sub_id, user)
    if s.status not in ("farmer_confirmation_pending", "confirmed", "agent_assigned"):
        raise HTTPException(409, "Order can only be declined before collection")
    order_svc.farmer_decline(db, s, user, data.reason)
    db.commit()
    return suborder_out(s, user)


@router.post("/farmer/orders/{sub_id}/handover")
def self_pickup_handover(sub_id: int, data: OTPIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    """Self-pickup orders: farmer verifies the consumer's OTP at the farm gate."""
    s = _farmer_sub(db, sub_id, user)
    if s.order.fulfilment_preference != "self_pickup" or s.status != "confirmed":
        raise HTTPException(409, "Not a confirmed self-pickup order")
    if s.otp_attempts >= 5:
        raise HTTPException(429, "Too many wrong attempts")
    if not hmac.compare_digest(data.otp, s.delivery_otp):
        s.otp_attempts += 1
        db.commit()
        raise HTTPException(400, "Incorrect OTP")
    from ..services import inventory
    for r in s.reservations:
        inventory.commit(db, r)
    order_svc.set_status(db, s, "delivered", user, "self-pickup OTP verified")
    notify(db, s.order.consumer_id, "delivered", "Pickup complete", f"Order {s.order.order_code} handed over.",
           f"/consumer/orders/{s.order_id}")
    db.commit()
    return suborder_out(s, user)


@router.get("/farmer/orders/{sub_id}/qr.png", response_class=Response)
def pickup_qr(sub_id: int, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    """Order-specific pickup QR — the agent scans it at the farm to confirm collection."""
    s = _farmer_sub(db, sub_id, user)
    if s.status not in ("confirmed", "agent_assigned"):
        raise HTTPException(409, "QR is available only for confirmed orders awaiting pickup")
    img = qrcode.make(f"HC-PICKUP:{s.id}:{s.pickup_qr_token}")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})
