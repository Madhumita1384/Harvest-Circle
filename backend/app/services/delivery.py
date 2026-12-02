"""Delivery-agent workflow: discovery, accept/reject, QR pickup, OTP hand-over and active-only tracking."""
import hmac

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import utcnow
from ..models import (AgentLocation, AgentProfile, ApprovalStatus, AssignmentRejection, DeliveryAssignment, User)
from . import inventory
from .geo import eta_minutes, haversine_km, valid_coords
from .notifications import notify
from .orders import set_status
from .realtime import queue_push


def _agent_point(agent: AgentProfile) -> tuple[float, float] | None:
    if agent.base_lat is None or agent.base_lng is None:
        return None
    return agent.base_lat, agent.base_lng


def notify_nearby_agents(db: Session, a: DeliveryAssignment) -> int:
    agents = db.scalars(select(AgentProfile).join(User, User.id == AgentProfile.user_id).where(
        AgentProfile.approval_status == ApprovalStatus.approved, AgentProfile.is_available.is_(True),
        User.is_active.is_(True))).all()
    n = 0
    for ag in agents:
        p = _agent_point(ag)
        if p and haversine_km(*p, a.pickup_lat, a.pickup_lng) <= settings.agent_search_radius_km:
            notify(db, ag.user_id, "assignment_available", "New delivery near you",
                   f"Pickup {a.distance_km:.1f} km trip, earning ₹{a.agent_fee:.0f}", "/agent")
            n += 1
    if n == 0:
        _alert_admins(db, f"No available delivery agent within {settings.agent_search_radius_km:g} km for "
                          f"order {a.suborder.order.order_code}. Manual assignment may be needed.")
    return n


def _alert_admins(db: Session, body: str) -> None:
    from ..models import Role
    for admin in db.scalars(select(User).where(User.role == Role.admin, User.is_active.is_(True))):
        notify(db, admin.id, "ops_alert", "Delivery needs attention", body, "/admin/deliveries")


def open_assignments_for(db: Session, agent_user: User) -> list[tuple[DeliveryAssignment, float]]:
    ag = agent_user.agent
    p = _agent_point(ag)
    rejected = select(AssignmentRejection.assignment_id).where(AssignmentRejection.agent_id == agent_user.id)
    rows = db.scalars(select(DeliveryAssignment).where(DeliveryAssignment.status == "open",
                                                       DeliveryAssignment.id.not_in(rejected))).all()
    out = []
    for a in rows:
        d = haversine_km(*p, a.pickup_lat, a.pickup_lng) if p else None
        if d is None or d <= settings.agent_search_radius_km:
            out.append((a, round(d, 2) if d is not None else None))
    out.sort(key=lambda t: (t[1] is None, t[1]))
    return out


def accept(db: Session, a: DeliveryAssignment, agent: User, by_admin: User | None = None) -> None:
    if a.status != "open":
        raise HTTPException(409, "This assignment is no longer available")
    active = db.scalar(select(DeliveryAssignment).where(DeliveryAssignment.agent_id == agent.id,
                                                       DeliveryAssignment.status.in_(["accepted", "picked_up",
                                                                                      "in_transit"])))
    if active and len(_active_list(db, agent.id)) >= 3:
        raise HTTPException(409, "You already have 3 active deliveries")
    a.agent_id = agent.id
    a.status = "accepted"
    a.accepted_at = utcnow()
    a.tracking_active = True
    a.assigned_by_admin = by_admin is not None
    sub = a.suborder
    set_status(db, sub, "agent_assigned", by_admin or agent,
               "assigned by admin" if by_admin else "agent accepted assignment")
    notify(db, sub.order.consumer_id, "agent_assigned", "Delivery agent assigned",
           f"{agent.name} will collect order {sub.order.order_code} from the farm.",
           f"/consumer/orders/{sub.order_id}")
    notify(db, sub.farmer_id, "agent_assigned", "Delivery agent on the way",
           f"{agent.name} will collect order {sub.order.order_code}. Show them the pickup QR code.",
           f"/farmer/orders/{sub.id}")
    if by_admin:
        notify(db, agent.id, "assignment_assigned", "You were assigned a delivery",
               f"Order {sub.order.order_code}", "/agent")


def _active_list(db: Session, agent_id: int):
    return db.scalars(select(DeliveryAssignment).where(DeliveryAssignment.agent_id == agent_id,
                                                       DeliveryAssignment.status.in_(["accepted", "picked_up",
                                                                                      "in_transit"]))).all()


def reject(db: Session, a: DeliveryAssignment, agent: User, reason: str | None) -> None:
    if a.status == "open":
        db.add(AssignmentRejection(assignment_id=a.id, agent_id=agent.id, reason=reason))
        return
    if a.agent_id != agent.id or a.status != "accepted":
        raise HTTPException(409, "You can only release an assignment before pickup")
    # Agent drops an accepted job before pickup: re-open it for others
    db.add(AssignmentRejection(assignment_id=a.id, agent_id=agent.id, reason=reason))
    a.agent_id, a.status, a.tracking_active, a.accepted_at = None, "open", False, None
    set_status(db, a.suborder, "confirmed", agent, f"agent released assignment: {reason or 'no reason'}")
    notify_nearby_agents(db, a)


def confirm_pickup(db: Session, a: DeliveryAssignment, agent: User, scanned_token: str) -> None:
    sub = a.suborder
    if a.agent_id != agent.id or a.status != "accepted":
        raise HTTPException(409, "Assignment is not awaiting pickup by you")
    if not hmac.compare_digest(scanned_token.strip(), sub.pickup_qr_token):
        raise HTTPException(400, "QR code does not match this order")
    for r in sub.reservations:
        inventory.commit(db, r)
    a.status = "picked_up"
    a.picked_up_at = utcnow()
    set_status(db, sub, "collected", agent, "QR verified at farm")
    set_status(db, sub, "out_for_delivery", agent, "agent departed farm")
    a.status = "in_transit"
    notify(db, sub.order.consumer_id, "out_for_delivery", "Your produce is on the way",
           f"Order {sub.order.order_code} was collected. Keep your delivery OTP ready.",
           f"/consumer/orders/{sub.order_id}", external=True)
    notify(db, sub.farmer_id, "collected", "Produce collected", f"Order {sub.order.order_code} collected.",
           f"/farmer/orders/{sub.id}")


def verify_otp(db: Session, a: DeliveryAssignment, agent: User, code: str) -> None:
    sub = a.suborder
    if a.agent_id != agent.id or a.status != "in_transit":
        raise HTTPException(409, "Assignment is not out for delivery")
    if sub.otp_attempts >= settings.otp_max_attempts:
        raise HTTPException(429, "Too many wrong OTP attempts. Contact support to complete this delivery.")
    if not hmac.compare_digest(code.strip(), sub.delivery_otp):
        sub.otp_attempts += 1
        db.commit()
        left = settings.otp_max_attempts - sub.otp_attempts
        raise HTTPException(400, f"Incorrect OTP. {left} attempt(s) left.")
    a.status = "delivered"
    a.delivered_at = utcnow()
    a.tracking_active = False  # stop tracking immediately
    set_status(db, sub, "delivered", agent, "OTP verified by consumer")
    notify(db, sub.order.consumer_id, "delivered", "Delivered", f"Order {sub.order.order_code} delivered. "
           "Please rate the farmer.", f"/consumer/orders/{sub.order_id}")
    notify(db, sub.farmer_id, "delivered", "Sale completed",
           f"Order {sub.order.order_code} delivered — ₹{sub.goods_total:.0f} added to earnings.", "/farmer")


def record_location(db: Session, a: DeliveryAssignment, agent: User, lat: float, lng: float,
                    accuracy: float | None) -> dict:
    if a.agent_id != agent.id:
        raise HTTPException(403, "Not your assignment")
    if not a.tracking_active or a.status not in ("accepted", "picked_up", "in_transit"):
        raise HTTPException(409, "Tracking is only allowed during an active assignment")
    if not valid_coords(lat, lng):
        raise HTTPException(422, "Invalid coordinates")
    now = utcnow()
    db.add(AgentLocation(assignment_id=a.id, agent_id=agent.id, lat=lat, lng=lng, accuracy_m=accuracy,
                         recorded_at=now))
    a.last_lat, a.last_lng, a.last_location_at = lat, lng, now
    target = (a.pickup_lat, a.pickup_lng) if a.status == "accepted" else (a.drop_lat, a.drop_lng)
    remaining = haversine_km(lat, lng, *target)
    msg = {"type": "location", "assignment_id": a.id, "lat": lat, "lng": lng, "at": now.isoformat() + "Z",
           "phase": "to_pickup" if a.status == "accepted" else "to_customer",
           "remaining_km": round(remaining, 2), "eta_min": eta_minutes(remaining)}
    queue_push(db, f"track:{a.suborder_id}", msg)
    return msg
