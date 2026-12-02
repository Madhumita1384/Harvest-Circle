from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DeliveryAssignment, User
from ..schemas import LocationIn, OptionalReason, OTPIn, QRIn
from ..security import require_approved_agent
from ..serializers import iso, suborder_out
from ..services import delivery as svc
from ..services.geo import eta_minutes, haversine_km

router = APIRouter(prefix="/agent", tags=["delivery agent"])


def _assignment_out(a: DeliveryAssignment, agent: User, distance_to_pickup: float | None = None) -> dict:
    sub = a.suborder
    d = {"id": a.id, "status": a.status, "distance_km": a.distance_km, "agent_fee": a.agent_fee,
         "created_at": iso(a.created_at), "accepted_at": iso(a.accepted_at), "picked_up_at": iso(a.picked_up_at),
         "delivered_at": iso(a.delivered_at), "order_code": sub.order.order_code, "suborder_id": sub.id,
         "order_id": sub.order_id, "items": [f"{i.quantity:g} {i.unit} {i.crop.name}" for i in sub.items],
         "delivery_date": iso(sub.order.delivery_date), "window_start": iso(sub.order.window_start),
         "window_end": iso(sub.order.window_end),
         "pickup_area": f"{sub.farmer.village}, {sub.farmer.district}",
         "pickup_approx": {"lat": round(a.pickup_lat, 2), "lng": round(a.pickup_lng, 2)},
         "drop_approx": {"lat": round(a.drop_lat, 2), "lng": round(a.drop_lng, 2)},
         "distance_to_pickup_km": distance_to_pickup}
    if a.agent_id == agent.id:  # full details only once the agent is responsible for the job
        d["detail"] = suborder_out(sub, agent)
        d["pickup"] = {"lat": a.pickup_lat, "lng": a.pickup_lng}
        d["drop"] = {"lat": a.drop_lat, "lng": a.drop_lng}
    return d


def _mine(db: Session, assignment_id: int, user: User) -> DeliveryAssignment:
    a = db.get(DeliveryAssignment, assignment_id)
    if not a:
        raise HTTPException(404, "Assignment not found")
    return a


@router.get("/assignments/available")
def available(user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    if not user.agent.is_available:
        return {"online": False, "items": []}
    return {"online": True, "items": [_assignment_out(a, user, d) for a, d in svc.open_assignments_for(db, user)]}


@router.get("/assignments")
def my_assignments(user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    rows = db.scalars(select(DeliveryAssignment).where(DeliveryAssignment.agent_id == user.id)
                      .order_by(DeliveryAssignment.created_at.desc())).all()
    active = [a for a in rows if a.status in ("accepted", "picked_up", "in_transit")]
    history = [a for a in rows if a.status not in ("accepted", "picked_up", "in_transit")]
    return {"active": [_assignment_out(a, user) for a in active],
            "history": [_assignment_out(a, user) for a in history]}


@router.get("/assignments/{assignment_id}")
def assignment_detail(assignment_id: int, user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    if a.agent_id not in (None, user.id):
        raise HTTPException(403, "Assigned to another agent")
    return _assignment_out(a, user)


@router.post("/assignments/{assignment_id}/accept")
def accept(assignment_id: int, user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    svc.accept(db, a, user)
    db.commit()
    return _assignment_out(a, user)


@router.post("/assignments/{assignment_id}/reject")
def reject(assignment_id: int, data: OptionalReason, user: User = Depends(require_approved_agent),
           db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    svc.reject(db, a, user, data.reason)
    db.commit()
    return {"ok": True}


@router.post("/assignments/{assignment_id}/pickup")
def pickup(assignment_id: int, data: QRIn, user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    token = data.token
    if token.startswith("HC-PICKUP:"):  # full QR payload: HC-PICKUP:<suborder>:<token>
        parts = token.split(":", 2)
        if len(parts) != 3 or parts[1] != str(a.suborder_id):
            raise HTTPException(400, "This QR code belongs to a different order")
        token = parts[2]
    svc.confirm_pickup(db, a, user, token)
    db.commit()
    return _assignment_out(a, user)


@router.post("/assignments/{assignment_id}/deliver")
def deliver(assignment_id: int, data: OTPIn, user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    svc.verify_otp(db, a, user, data.otp)
    db.commit()
    return _assignment_out(a, user)


@router.post("/assignments/{assignment_id}/location")
def location(assignment_id: int, data: LocationIn, user: User = Depends(require_approved_agent),
             db: Session = Depends(get_db)):
    a = _mine(db, assignment_id, user)
    msg = svc.record_location(db, a, user, data.lat, data.lng, data.accuracy_m)
    db.commit()
    return msg


@router.get("/earnings")
def earnings(user: User = Depends(require_approved_agent), db: Session = Depends(get_db)):
    done = db.scalars(select(DeliveryAssignment).where(DeliveryAssignment.agent_id == user.id,
                                                       DeliveryAssignment.status == "delivered")).all()
    total = sum(a.agent_fee for a in done)
    by_day: dict[str, float] = {}
    for a in done:
        k = (a.delivered_at or a.created_at).date().isoformat()
        by_day[k] = by_day.get(k, 0) + a.agent_fee
    return {"completed_deliveries": len(done), "total_earnings": round(total, 2),
            "total_distance_km": round(sum(a.distance_km for a in done), 1),
            "by_day": [{"date": k, "amount": v} for k, v in sorted(by_day.items())]}
