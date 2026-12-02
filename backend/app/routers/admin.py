from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import (AdminAction, AgentProfile, ApprovalStatus, Complaint, DeliveryAssignment, InventoryBatch,
                      Order, Role, SellerOrder, User)
from ..schemas import ComplaintResolve, FlagIn, ManualAssign, ReasonIn
from ..security import require_admin
from ..serializers import batch_out, iso, order_out, user_out
from ..services import delivery as delivery_svc
from ..services import orders as order_svc
from ..services.geo import haversine_km
from ..services.metrics import platform_metrics
from ..services.notifications import notify
from ..utils import paginate

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _log(db: Session, admin: User, action: str, ttype: str, tid: int, note: str | None = None):
    db.add(AdminAction(admin_id=admin.id, action=action, target_type=ttype, target_id=tid, note=note))


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    count = lambda stmt: db.scalar(select(func.count()).select_from(stmt.subquery()))  # noqa: E731
    return {
        "users": {r.value: count(select(User).where(User.role == r)) for r in Role},
        "agents_pending": count(select(AgentProfile).where(AgentProfile.approval_status == ApprovalStatus.pending)),
        "active_listings": count(select(InventoryBatch).where(InventoryBatch.status == "active",
                                                              InventoryBatch.is_listed.is_(True))),
        "orders_by_status": dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all()),
        "open_assignments": count(select(DeliveryAssignment).where(DeliveryAssignment.status == "open")),
        "complaints_open": count(select(Complaint).where(Complaint.status.in_(["open", "investigating"]))),
        "flagged_users": count(select(User).where(User.is_flagged.is_(True))),
        "metrics": platform_metrics(db),
    }


@router.get("/metrics")
def metrics(include_demo: bool = True, db: Session = Depends(get_db)):
    return platform_metrics(db, include_demo)


@router.get("/users")
def users(role: Role | None = None, q: str | None = None, flagged: bool | None = None, page: int = Query(1, ge=1),
          size: int = Query(25, le=100), db: Session = Depends(get_db)):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.name.ilike(like), User.email.ilike(like), User.phone.ilike(like)))
    if flagged is not None:
        stmt = stmt.where(User.is_flagged.is_(flagged))
    return paginate(db, stmt.order_by(User.created_at.desc()), page, size,
                    lambda u: {**user_out(u), "is_flagged": u.is_flagged, "flag_reason": u.flag_reason,
                               "last_login_at": iso(u.last_login_at)})


def _user(db, uid) -> User:
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    return u


@router.post("/users/{uid}/deactivate")
def deactivate(uid: int, data: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    if u.role == Role.admin:
        raise HTTPException(403, "Administrators cannot be deactivated here")
    u.is_active = False
    if u.agent:
        u.agent.is_available = False
    if u.role == Role.farmer:
        for b in db.scalars(select(InventoryBatch).where(InventoryBatch.farmer_id == u.id,
                                                         InventoryBatch.status == "active")):
            b.status = "paused"
    _log(db, admin, "deactivate", "user", uid, data.reason)
    db.commit()
    return user_out(u)


@router.post("/users/{uid}/activate")
def activate(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    u.is_active = True
    _log(db, admin, "activate", "user", uid)
    db.commit()
    return user_out(u)


@router.post("/users/{uid}/flag")
def flag(uid: int, data: FlagIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    u.is_flagged, u.flag_reason = True, data.reason
    _log(db, admin, "flag", "user", uid, data.reason)
    db.commit()
    return user_out(u)


@router.post("/users/{uid}/unflag")
def unflag(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    u.is_flagged, u.flag_reason = False, None
    _log(db, admin, "unflag", "user", uid)
    db.commit()
    return user_out(u)


@router.get("/agents")
def agents(status: ApprovalStatus | None = None, db: Session = Depends(get_db)):
    stmt = select(AgentProfile)
    if status:
        stmt = stmt.where(AgentProfile.approval_status == status)
    out = []
    for a in db.scalars(stmt):
        active = db.scalar(select(func.count()).where(DeliveryAssignment.agent_id == a.user_id,
                                                      DeliveryAssignment.status.in_(["accepted", "in_transit"])))
        out.append({**user_out(a.user), "active_jobs": active})
    return out


@router.post("/agents/{uid}/approve")
def approve_agent(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    if not u.agent:
        raise HTTPException(404, "Not a delivery agent")
    u.agent.approval_status, u.agent.approved_by, u.agent.approved_at = ApprovalStatus.approved, admin.id, utcnow()
    notify(db, u.id, "agent_approved", "Account approved", "You can now go online and accept deliveries.", "/agent",
           external=True)
    _log(db, admin, "approve_agent", "user", uid)
    db.commit()
    return user_out(u)


@router.post("/agents/{uid}/reject")
def reject_agent(uid: int, data: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _user(db, uid)
    if not u.agent:
        raise HTTPException(404, "Not a delivery agent")
    u.agent.approval_status = ApprovalStatus.rejected
    u.agent.is_available = False
    notify(db, u.id, "agent_rejected", "Registration not approved", data.reason, None)
    _log(db, admin, "reject_agent", "user", uid, data.reason)
    db.commit()
    return user_out(u)


@router.get("/orders")
def orders(status: str | None = None, q: str | None = None, page: int = Query(1, ge=1), size: int = Query(25, le=100),
           admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(Order)
    if status:
        stmt = stmt.where(Order.status == status)
    if q:
        stmt = stmt.where(Order.order_code.ilike(f"%{q}%"))
    return paginate(db, stmt.order_by(Order.created_at.desc()), page, size, lambda o: order_out(o, admin))


@router.get("/transactions")
def transactions(page: int = Query(1, ge=1), size: int = Query(50, le=200), admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    stmt = select(SellerOrder).order_by(SellerOrder.created_at.desc())
    return paginate(db, stmt, page, size, lambda s: {
        "suborder_id": s.id, "order_id": s.order_id, "order_code": s.order.order_code, "status": s.status,
        "consumer": s.order.consumer.name, "farmer": s.farmer.user.name, "goods_total": s.goods_total,
        "delivery_fee": s.delivery_fee, "payment_status": s.order.payment_status,
        "agent": s.assignment.agent.name if s.assignment and s.assignment.agent else None,
        "created_at": iso(s.created_at), "delivered_at": iso(s.delivered_at), "is_demo": s.order.is_demo})


@router.get("/deliveries")
def deliveries(status: str | None = "open", db: Session = Depends(get_db)):
    stmt = select(DeliveryAssignment)
    if status:
        stmt = stmt.where(DeliveryAssignment.status == status)
    out = []
    for a in db.scalars(stmt.order_by(DeliveryAssignment.created_at.desc())):
        cands = []
        for ag in db.scalars(select(AgentProfile).where(AgentProfile.approval_status == ApprovalStatus.approved)):
            if not ag.user.is_active:
                continue
            d = haversine_km(ag.base_lat, ag.base_lng, a.pickup_lat, a.pickup_lng) if ag.base_lat else None
            cands.append({"id": ag.user_id, "name": ag.user.name, "is_available": ag.is_available,
                          "distance_km": round(d, 1) if d is not None else None})
        out.append({"id": a.id, "status": a.status, "order_code": a.suborder.order.order_code,
                    "order_id": a.suborder.order_id, "farmer": a.suborder.farmer.user.name,
                    "distance_km": a.distance_km, "created_at": iso(a.created_at),
                    "agent": a.agent.name if a.agent else None,
                    "candidates": sorted(cands, key=lambda c: (c["distance_km"] is None, c["distance_km"]))})
    return out


@router.post("/assignments/{aid}/assign")
def manual_assign(aid: int, data: ManualAssign, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    a = db.get(DeliveryAssignment, aid)
    agent = db.get(User, data.agent_id)
    if not a or not agent or not agent.agent or agent.agent.approval_status != ApprovalStatus.approved:
        raise HTTPException(404, "Assignment or approved agent not found")
    delivery_svc.accept(db, a, agent, by_admin=admin)
    _log(db, admin, "manual_assign", "assignment", aid, f"agent {agent.id}")
    db.commit()
    return {"ok": True}


@router.post("/suborders/{sid}/cancel")
def admin_cancel(sid: int, data: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = db.get(SellerOrder, sid)
    if not s:
        raise HTTPException(404, "Not found")
    order_svc.cancel_suborder(db, s, admin, f"Cancelled by admin: {data.reason}")
    _log(db, admin, "cancel_order", "suborder", sid, data.reason)
    db.commit()
    return order_out(s.order, admin)


@router.get("/listings")
def listings(status: str | None = None, page: int = Query(1, ge=1), size: int = Query(25, le=100),
             db: Session = Depends(get_db)):
    stmt = select(InventoryBatch)
    if status:
        stmt = stmt.where(InventoryBatch.status == status)
    return paginate(db, stmt.order_by(InventoryBatch.created_at.desc()), page, size,
                    lambda b: batch_out(b, owner=True))


@router.post("/listings/{bid}/suspend")
def suspend_listing(bid: int, data: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    b = db.get(InventoryBatch, bid)
    if not b:
        raise HTTPException(404, "Listing not found")
    b.status = "paused"
    b.is_listed = False
    notify(db, b.farmer_id, "listing_suspended", "Listing suspended by admin", data.reason, "/farmer/inventory")
    _log(db, admin, "suspend_listing", "listing", bid, data.reason)
    db.commit()
    return batch_out(b, owner=True)


@router.get("/complaints")
def complaints(status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Complaint)
    if status:
        stmt = stmt.where(Complaint.status == status)
    out = []
    for c in db.scalars(stmt.order_by(Complaint.created_at.desc())):
        raiser = db.get(User, c.raised_by)
        against = db.get(User, c.against_user_id) if c.against_user_id else None
        order = db.get(Order, c.order_id) if c.order_id else None
        out.append({"id": c.id, "order_id": c.order_id, "order_code": order.order_code if order else None,
                    "suborder_id": c.suborder_id, "category": c.category, "description": c.description,
                    "status": c.status, "resolution": c.resolution, "refund_amount": c.refund_amount,
                    "raised_by": {"id": raiser.id, "name": raiser.name, "role": raiser.role.value},
                    "against": {"id": against.id, "name": against.name, "role": against.role.value} if against else None,
                    "created_at": iso(c.created_at), "resolved_at": iso(c.resolved_at)})
    return out


@router.post("/complaints/{cid}/resolve")
def resolve(cid: int, data: ComplaintResolve, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(Complaint, cid)
    if not c:
        raise HTTPException(404, "Complaint not found")
    c.status, c.resolution, c.handled_by = data.status, data.resolution, admin.id
    if data.status in ("resolved", "rejected"):
        c.resolved_at = utcnow()
    order = db.get(Order, c.order_id) if c.order_id else None
    if data.refund_amount and order:
        if data.refund_amount > order.total - order.refund_amount + 1e-6:
            raise HTTPException(422, "Refund exceeds the amount paid")
        c.refund_amount = data.refund_amount
        order.refund_amount = round(order.refund_amount + data.refund_amount, 2)
        order.payment_status = "refunded" if order.refund_amount >= order.total - 1e-6 else "partially_refunded"
    sub = db.get(SellerOrder, c.suborder_id) if c.suborder_id else None
    if sub and sub.status == "disputed" and data.status in ("resolved", "rejected"):
        order_svc.set_status(db, sub, "delivered", admin, f"dispute closed: {data.resolution}")
    if data.deactivate_user_id:
        u = _user(db, data.deactivate_user_id)
        if u.role != Role.admin:
            u.is_active = False
            _log(db, admin, "deactivate", "user", u.id, f"complaint {cid}")
    notify(db, c.raised_by, "complaint_update", f"Complaint #{c.id} {data.status}", data.resolution,
           f"/support")
    _log(db, admin, f"complaint_{data.status}", "complaint", cid, data.resolution)
    db.commit()
    return {"ok": True}


@router.get("/actions")
def actions(db: Session = Depends(get_db)):
    rows = db.scalars(select(AdminAction).order_by(AdminAction.created_at.desc()).limit(200))
    return [{"id": a.id, "admin_id": a.admin_id, "action": a.action, "target_type": a.target_type,
             "target_id": a.target_id, "note": a.note, "at": iso(a.created_at)} for a in rows]
