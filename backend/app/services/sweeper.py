"""Periodic housekeeping that enforces time-based business rules:

* offers past `expires_at`                      -> expired (consumer + farmer notified)
* listings past `valid_until`                   -> expired
* orders not confirmed by the farmer in time    -> cancelled, stock hold released, consumer asked to pick again
* requests with no offers after N hours         -> consumer alerted with options (once)
* requests past their delivery deadline         -> expired
* group purchases past join deadline            -> offers_open or failed (minimum rules)
* deliveries past their window                  -> consumer + admins alerted (once)
"""
import asyncio
import logging
from datetime import time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, utcnow
from ..models import DemandRequest, GroupPurchase, InventoryBatch, Offer, Role, SellerOrder, User
from . import orders as order_svc
from .groups import close_joining
from .notifications import notify
from ..utils import ist_to_utc

log = logging.getLogger("harvestcircle.sweeper")


def sweep(db: Session) -> dict:
    now = utcnow()
    stats = {"offers_expired": 0, "listings_expired": 0, "orders_unconfirmed": 0, "requests_expired": 0,
             "unanswered_alerts": 0, "groups_closed": 0, "late_alerts": 0}
    system = None

    for o in db.scalars(select(Offer).where(Offer.status == "submitted", Offer.expires_at <= now)):
        o.status = "expired"
        stats["offers_expired"] += 1
        notify(db, o.farmer_id, "offer_expired", "Your offer expired",
               f"Offer of {o.quantity_offered:g} {o.unit} {o.crop.name} was not selected in time.", "/farmer/offers")
        if o.request and o.request.status in ("open", "offers_received"):
            notify(db, o.request.consumer_id, "offer_expired", "An offer expired",
                   f"{o.farmer.user.name}'s offer for {o.crop.name} has expired.", f"/consumer/requests/{o.request_id}")
            order_svc._reopen_request(db, o.request_id)

    for b in db.scalars(select(InventoryBatch).where(InventoryBatch.status == "active", InventoryBatch.valid_until <= now)):
        b.status = "expired"
        stats["listings_expired"] += 1
        notify(db, b.farmer_id, "listing_expired", "Listing expired",
               f"{b.crop.name} batch {b.batch_code} reached its validity date.", "/farmer/inventory")

    for s in db.scalars(select(SellerOrder).where(SellerOrder.status == "farmer_confirmation_pending",
                                                  SellerOrder.confirm_deadline <= now)):
        system = system or db.scalar(select(User).where(User.role == Role.admin))
        order_svc.cancel_suborder(db, s, system, "Farmer did not confirm within the confirmation window")
        stats["orders_unconfirmed"] += 1
        notify(db, s.order.consumer_id, "order_unconfirmed", "Farmer did not confirm in time",
               "No payment was taken for this part of the order. You can choose another offer or listing.",
               f"/consumer/orders/{s.order_id}")

    alert_before = now - timedelta(hours=settings.unanswered_request_alert_hours)
    for r in db.scalars(select(DemandRequest).where(DemandRequest.status == "open",
                                                    DemandRequest.unanswered_alert_sent.is_(False),
                                                    DemandRequest.created_at <= alert_before)):
        r.unanswered_alert_sent = True
        stats["unanswered_alerts"] += 1
        notify(db, r.consumer_id, "request_unanswered", f"No offers yet for {r.crop.name}",
               "You can widen the search radius, change the delivery time, or wait to be notified.",
               f"/consumer/requests/{r.id}")

    for r in db.scalars(select(DemandRequest).where(DemandRequest.status.in_(["open", "offers_received"]),
                                                    DemandRequest.expires_at <= now)):
        r.status = "expired"
        stats["requests_expired"] += 1
        for o in r.offers:
            if o.status == "submitted":
                o.status = "expired"
        notify(db, r.consumer_id, "request_expired", f"Request for {r.crop.name} expired",
               "The delivery deadline passed without a confirmed order.", f"/consumer/requests/{r.id}")

    for g in db.scalars(select(GroupPurchase).where(GroupPurchase.status == "collecting",
                                                    GroupPurchase.join_deadline <= now)):
        close_joining(db, g)
        stats["groups_closed"] += 1
    for g in db.scalars(select(GroupPurchase).where(GroupPurchase.status == "offers_open",
                                                    GroupPurchase.offer_deadline <= now)):
        g.status = "failed"
        for p in g.participants:
            if p.status == "joined":
                notify(db, p.consumer_id, "group_update", f"Group '{g.title}' closed",
                       "No offer was awarded before the deadline. Nobody has been charged.", f"/consumer/groups/{g.id}")

    for s in db.scalars(select(SellerOrder).where(SellerOrder.status.in_(["confirmed", "agent_assigned",
                                                                          "collected", "out_for_delivery"]),
                                                  SellerOrder.late_alert_sent.is_(False))):
        o = s.order
        if not o.delivery_date:
            continue
        if ist_to_utc(o.delivery_date, o.window_end, default=time(21, 0)) < now:
            s.late_alert_sent = True
            stats["late_alerts"] += 1
            notify(db, o.consumer_id, "delivery_late", "Delivery window missed",
                   f"Order {o.order_code} is running late. You may cancel before collection or raise a complaint.",
                   f"/consumer/orders/{o.id}")
            for admin in db.scalars(select(User).where(User.role == Role.admin)):
                notify(db, admin.id, "delivery_late", "Missed delivery window",
                       f"Order {o.order_code} ({s.status}) passed its window.", f"/admin/orders/{o.id}")
    db.commit()
    return stats


async def sweeper_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_run_once)
        except Exception:  # keep the loop alive
            log.exception("sweep failed")
        await asyncio.sleep(settings.background_sweep_seconds)


def _run_once() -> None:
    db = SessionLocal()
    try:
        stats = sweep(db)
        if any(stats.values()):
            log.info("sweep: %s", stats)
    finally:
        db.close()
