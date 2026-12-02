"""Order lifecycle (state machine), audited status changes, fees and the farmer-confirmation step."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..database import utcnow
from ..models import (DeliveryAssignment, DemandRequest, FarmerProfile, InventoryBatch, Offer, Order, OrderItem,
                      OrderStatusEvent, SellerOrder, User)
from . import inventory
from .codes import otp, qr_token, short_code
from .geo import haversine_km
from .notifications import notify, push_event

# Allowed sub-order transitions. Anything else is rejected — no silent jumps.
TRANSITIONS: dict[str, set[str]] = {
    "farmer_confirmation_pending": {"confirmed", "farmer_declined", "cancelled"},
    "confirmed": {"agent_assigned", "delivered", "cancelled", "farmer_declined"},  # delivered = self-pickup handover
    "agent_assigned": {"collected", "confirmed", "cancelled", "farmer_declined"},  # -> confirmed if agent drops it
    "collected": {"out_for_delivery", "delivered", "disputed", "cancelled"},
    "out_for_delivery": {"delivered", "disputed", "cancelled"},
    "delivered": {"disputed"},
    "disputed": {"delivered", "cancelled"},
    "farmer_declined": set(),
    "cancelled": set(),
}
PROGRESS = ["farmer_confirmation_pending", "confirmed", "agent_assigned", "collected", "out_for_delivery",
            "delivered"]
TERMINAL_FAIL = {"cancelled", "farmer_declined"}


def delivery_fee_for(distance_km: float) -> float:
    return round(settings.delivery_fee_base + settings.delivery_fee_per_km * distance_km, 0)


def platform_fee_for(goods_total: float) -> float:
    return round(goods_total * settings.platform_commission_pct / 100, 2)


def log_event(db: Session, order: Order, sub: SellerOrder | None, frm: str | None, to: str,
              actor: User | None, note: str | None = None) -> None:
    db.add(OrderStatusEvent(order_id=order.id, suborder_id=sub.id if sub else None, from_status=frm, to_status=to,
                            actor_id=actor.id if actor else None,
                            actor_role=actor.role.value if actor else "system", note=note))


def set_status(db: Session, sub: SellerOrder, to: str, actor: User | None, note: str | None = None) -> None:
    frm = sub.status
    if to not in TRANSITIONS.get(frm, set()):
        raise HTTPException(409, f"Cannot change order status from '{frm}' to '{to}'")
    sub.status = to
    now = utcnow()
    if to == "confirmed" and not sub.confirmed_at:
        sub.confirmed_at = now
    elif to == "collected":
        sub.collected_at = now
    elif to == "delivered":
        sub.delivered_at = now
    elif to in TERMINAL_FAIL:
        sub.cancelled_at = now
    log_event(db, sub.order, sub, frm, to, actor, note)
    recompute_order(db, sub.order)
    payload = {"type": "order_status", "order_id": sub.order_id, "suborder_id": sub.id, "status": to}
    push_event(db, sub.order.consumer_id, payload)
    push_event(db, sub.farmer_id, payload)
    if sub.assignment and sub.assignment.agent_id:
        push_event(db, sub.assignment.agent_id, payload)


def recompute_order(db: Session, order: Order) -> None:
    db.flush()
    statuses = [s.status for s in order.suborders]
    old = order.status
    if not statuses:
        return
    if any(s == "disputed" for s in statuses):
        new = "disputed"
    elif all(s in TERMINAL_FAIL for s in statuses):
        new = "cancelled"
    else:
        active = [s for s in statuses if s not in TERMINAL_FAIL]
        new = min(active, key=PROGRESS.index)
    if new != old:
        order.status = new
        log_event(db, order, None, old, new, None, "aggregate status")
    # money
    active_subs = [s for s in order.suborders if s.status not in TERMINAL_FAIL]
    order.goods_total = round(sum(s.goods_total for s in active_subs), 2)
    order.delivery_fee = round(sum(s.delivery_fee for s in active_subs), 2)
    order.platform_fee = platform_fee_for(order.goods_total)
    if all(s.status == "delivered" for s in active_subs) and active_subs and \
            order.payment_status in ("pending", "authorized"):  # never overwrite a recorded refund
        order.payment_status = "paid"
    if new == "cancelled" and order.payment_status in ("authorized", "paid"):
        order.refund_amount = order.refund_amount or 0
        order.payment_status = "refunded"


@dataclass
class Line:
    farmer_id: int
    crop_id: int
    variety_id: int | None
    quantity: float
    unit: str
    price_per_unit: float
    offer_id: int | None = None
    batch_id: int | None = None


def create_order(db: Session, consumer: User, source: str, lines: list[Line], address: str, lat: float, lng: float,
                 delivery_date: date | None, window_start: time | None, window_end: time | None,
                 fulfilment: str = "delivery", request_id: int | None = None, group_id: int | None = None,
                 idempotency_key: str | None = None, reserve_now: bool = False) -> Order:
    if not lines:
        raise HTTPException(422, "Order has no items")
    order = Order(order_code=short_code("HC", 8), consumer_id=consumer.id, source=source, request_id=request_id,
                  group_id=group_id, delivery_address=address, delivery_lat=lat, delivery_lng=lng,
                  delivery_date=delivery_date, window_start=window_start, window_end=window_end,
                  fulfilment_preference=fulfilment, idempotency_key=idempotency_key,
                  is_demo=consumer.is_demo)
    db.add(order)
    db.flush()
    deadline = utcnow() + timedelta(minutes=settings.farmer_confirm_window_minutes)
    by_farmer: dict[int, list[Line]] = {}
    for ln in lines:
        by_farmer.setdefault(ln.farmer_id, []).append(ln)
    for farmer_id, flines in by_farmer.items():
        farmer = db.get(FarmerProfile, farmer_id)
        dist = haversine_km(farmer.lat, farmer.lng, lat, lng)
        sub = SellerOrder(order_id=order.id, farmer_id=farmer_id, offer_id=flines[0].offer_id,
                          pickup_qr_token=qr_token(), delivery_otp=otp(), distance_km=round(dist, 2),
                          confirm_deadline=deadline,
                          delivery_fee=delivery_fee_for(dist) if fulfilment == "delivery" else 0)
        db.add(sub)
        db.flush()
        for ln in flines:
            db.add(OrderItem(suborder_id=sub.id, batch_id=ln.batch_id, crop_id=ln.crop_id, variety_id=ln.variety_id,
                             quantity=ln.quantity, unit=ln.unit, price_per_unit=ln.price_per_unit))
            if reserve_now and ln.batch_id:
                inventory.reserve(db, ln.batch_id, ln.quantity, sub.id, expires_at=deadline)
        sub.goods_total = round(sum(ln.quantity * ln.price_per_unit for ln in flines), 2)
        log_event(db, order, sub, None, "farmer_confirmation_pending", consumer, f"order via {source}")
        notify(db, farmer_id, "order_pending", "New order awaiting your confirmation",
               f"Order {order.order_code}: please confirm availability before "
               f"{deadline.strftime('%d %b %H:%M')} UTC.", f"/farmer/orders/{sub.id}", external=True)
    db.flush()
    db.refresh(order)
    recompute_order(db, order)
    return order


def farmer_confirm(db: Session, sub: SellerOrder, farmer: User, batch_id: int | None = None) -> SellerOrder:
    """Farmer explicitly confirms and stock is atomically reserved; only then is the order 'confirmed'."""
    if sub.status != "farmer_confirmation_pending":
        raise HTTPException(409, f"Order is '{sub.status}', not awaiting confirmation")
    if sub.confirm_deadline and sub.confirm_deadline < utcnow():
        raise HTTPException(409, "Confirmation window has expired")
    held = [r for r in sub.reservations if r.status == "held"]
    if not held:  # request/group flow: reserve now from the chosen batch
        for item in sub.items:
            bid = batch_id or item.batch_id
            if not bid:
                raise HTTPException(422, "Select the inventory batch to reserve stock from")
            batch = db.get(InventoryBatch, bid)
            if not batch or batch.farmer_id != farmer.id or batch.crop_id != item.crop_id:
                raise HTTPException(422, "Batch must be your own stock of the same crop")
            if batch.unit != item.unit:
                raise HTTPException(422, f"Batch unit '{batch.unit}' does not match order unit '{item.unit}'")
            inventory.reserve(db, bid, item.quantity, sub.id)
            item.batch_id = bid
    else:
        for r in held:
            r.expires_at = None  # confirmed holds no longer expire
    set_status(db, sub, "confirmed", farmer, "farmer confirmed availability; stock reserved")
    if sub.offer:
        sub.offer.status = "confirmed"
        _update_request_progress(db, sub.offer.request_id)
    if sub.order.payment_status == "pending":
        sub.order.payment_status = "authorized"  # simulated payment hold
    notify(db, sub.order.consumer_id, "order_confirmed", "Farmer confirmed your order",
           f"Order {sub.order.order_code} is confirmed and stock is reserved for you.",
           f"/consumer/orders/{sub.order_id}", external=True)
    if sub.order.fulfilment_preference == "delivery":
        open_assignment(db, sub)
    return sub


def _record_refund(order: Order, sub: SellerOrder) -> None:
    refund = sub.goods_total + sub.delivery_fee
    order.refund_amount = round(order.refund_amount + refund, 2)
    order.payment_status = "refunded" if order.status == "cancelled" else "partially_refunded"


def farmer_decline(db: Session, sub: SellerOrder, actor: User, reason: str) -> None:
    for r in sub.reservations:
        inventory.release(db, r)
    sub.cancel_reason = reason
    was_charged = sub.order.payment_status in ("authorized", "paid", "partially_refunded")
    set_status(db, sub, "farmer_declined", actor, reason)
    if was_charged:
        _record_refund(sub.order, sub)
    if sub.assignment and sub.assignment.status in ("open", "accepted"):
        sub.assignment.status = "cancelled"
        sub.assignment.tracking_active = False
    if sub.offer:
        sub.offer.status = "declined"
        _reopen_request(db, sub.offer.request_id)
    notify(db, sub.order.consumer_id, "order_declined", "Farmer could not fulfil your order",
           f"Order {sub.order.order_code}: {reason}. Nothing was dispatched or substituted. "
           f"You can choose another offer or cancel.", f"/consumer/orders/{sub.order_id}", external=True)


def cancel_suborder(db: Session, sub: SellerOrder, actor: User | None, reason: str) -> None:
    """`actor` is None when the system (sweeper) cancels and no admin account exists."""
    for r in sub.reservations:
        inventory.release(db, r)  # held stock returns to the batch; committed stock is handled by dispute
    sub.cancel_reason = reason
    order = sub.order
    # captured before set_status: recompute_order already flips a fully-cancelled order to 'refunded'
    was_charged = order.payment_status in ("authorized", "paid", "partially_refunded")
    set_status(db, sub, "cancelled", actor, reason)
    if sub.assignment and sub.assignment.status not in ("delivered", "cancelled"):
        sub.assignment.status = "cancelled"
        sub.assignment.tracking_active = False
        if sub.assignment.agent_id:
            notify(db, sub.assignment.agent_id, "assignment_cancelled", "Delivery cancelled",
                   f"Order {sub.order.order_code} was cancelled: {reason}", "/agent")
    if sub.offer and sub.offer.status in ("selected", "confirmed"):
        sub.offer.status = "withdrawn" if actor and actor.role.value == "farmer" else "rejected"
        _reopen_request(db, sub.offer.request_id)
    if was_charged:
        _record_refund(order, sub)
    for uid in {order.consumer_id, sub.farmer_id} - {actor.id if actor else None}:
        notify(db, uid, "order_cancelled", "Order cancelled", f"Order {order.order_code}: {reason}",
               None, external=True)


def open_assignment(db: Session, sub: SellerOrder) -> DeliveryAssignment:
    from .delivery import notify_nearby_agents  # local import to avoid cycle
    farmer = sub.farmer
    a = sub.assignment
    if a is None:
        a = DeliveryAssignment(suborder_id=sub.id, pickup_lat=farmer.lat, pickup_lng=farmer.lng,
                               drop_lat=sub.order.delivery_lat, drop_lng=sub.order.delivery_lng,
                               distance_km=sub.distance_km or 0, agent_fee=sub.delivery_fee)
        db.add(a)
        db.flush()
        db.refresh(sub)
    notify_nearby_agents(db, a)
    return a


def _update_request_progress(db: Session, request_id: int | None) -> None:
    if not request_id:
        return
    req = db.get(DemandRequest, request_id)
    confirmed = sum(o.quantity_selected for o in req.offers if o.status == "confirmed")
    req.quantity_confirmed = confirmed
    req.status = "fulfilled" if confirmed >= req.quantity - 1e-6 else "partially_fulfilled"


def _reopen_request(db: Session, request_id: int | None) -> None:
    if not request_id:
        return
    req = db.get(DemandRequest, request_id)
    if req.status in ("cancelled", "expired"):
        return
    confirmed = sum(o.quantity_selected for o in req.offers if o.status == "confirmed")
    pending = [o for o in req.offers if o.status in ("selected", "confirmed")]
    req.quantity_confirmed = confirmed
    live = [o for o in req.offers if o.status == "submitted" and o.expires_at > utcnow()]
    if confirmed >= req.quantity - 1e-6:
        req.status = "fulfilled"
    elif pending:
        req.status = "partially_fulfilled" if confirmed else "offer_selected"
    else:
        req.status = "offers_received" if live else "open"


def can_view_order(user: User, order: Order) -> bool:
    if user.role.value == "admin" or order.consumer_id == user.id:
        return True
    return any(s.farmer_id == user.id or (s.assignment and s.assignment.agent_id == user.id)
               for s in order.suborders)
