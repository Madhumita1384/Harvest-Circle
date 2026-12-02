from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Complaint, Order, Review, Role, SellerOrder, User
from ..schemas import ComplaintIn, ReviewIn
from ..security import get_current_user, require_consumer
from ..serializers import iso
from ..services import orders as order_svc
from ..services.notifications import notify

router = APIRouter(tags=["reviews & complaints"])


@router.post("/reviews", status_code=201)
def add_review(data: ReviewIn, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    s = db.get(SellerOrder, data.suborder_id)
    if not s or s.order.consumer_id != user.id:
        raise HTTPException(404, "Order not found")
    if s.status != "delivered":
        raise HTTPException(409, "You can review after delivery")
    if db.scalar(select(Review).where(Review.suborder_id == s.id, Review.reviewer_id == user.id)):
        raise HTTPException(409, "You already reviewed this order")
    db.add(Review(suborder_id=s.id, reviewer_id=user.id, farmer_id=s.farmer_id, rating=data.rating,
                  comment=data.comment))
    notify(db, s.farmer_id, "review", f"New {data.rating}★ review", data.comment or "", "/farmer")
    db.commit()
    return {"ok": True}


@router.get("/farmers/{farmer_id}/reviews")
def farmer_reviews(farmer_id: int, db: Session = Depends(get_db)):
    rows = db.scalars(select(Review).where(Review.farmer_id == farmer_id).order_by(Review.created_at.desc())
                      .limit(50)).all()
    return [{"rating": r.rating, "comment": r.comment, "at": iso(r.created_at),
             "reviewer": db.get(User, r.reviewer_id).name.split(" ")[0]} for r in rows]


@router.get("/reviews/mine")
def my_reviews(user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    return [r.suborder_id for r in db.scalars(select(Review).where(Review.reviewer_id == user.id))]


@router.post("/complaints", status_code=201)
def raise_complaint(data: ComplaintIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.get(Order, data.order_id)
    if not order or not order_svc.can_view_order(user, order) or user.role == Role.admin:
        raise HTTPException(404, "Order not found")
    sub = None
    if data.suborder_id:
        sub = db.get(SellerOrder, data.suborder_id)
        if not sub or sub.order_id != order.id:
            raise HTTPException(404, "Sub-order not found")
    against = None
    if sub:
        if user.role == Role.consumer:
            # quality/quantity are the seller's responsibility; lateness/behaviour may concern the agent
            against = sub.assignment.agent_id if data.category in ("late", "behaviour") and sub.assignment and \
                sub.assignment.agent_id else sub.farmer_id
        elif user.role == Role.farmer:
            against = sub.assignment.agent_id if sub.assignment else order.consumer_id
        else:
            against = order.consumer_id
    c = Complaint(order_id=order.id, suborder_id=sub.id if sub else None, raised_by=user.id, against_user_id=against,
                  category=data.category, description=data.description)
    db.add(c)
    if sub and sub.status == "delivered" and data.category in ("quality", "quantity") and user.role == Role.consumer:
        order_svc.set_status(db, sub, "disputed", user, f"complaint: {data.category}")
    for admin in db.scalars(select(User).where(User.role == Role.admin)):
        notify(db, admin.id, "complaint", f"New complaint ({data.category})",
               f"Order {order.order_code}: {data.description[:120]}", "/admin/complaints")
    db.commit()
    return {"id": c.id, "status": c.status}


@router.get("/complaints/mine")
def my_complaints(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Complaint).where(Complaint.raised_by == user.id).order_by(Complaint.created_at.desc()))
    return [{"id": c.id, "order_id": c.order_id, "category": c.category, "description": c.description,
             "status": c.status, "resolution": c.resolution, "refund_amount": c.refund_amount,
             "created_at": iso(c.created_at)} for c in rows]
