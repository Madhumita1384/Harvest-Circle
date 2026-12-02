"""Measurable outcomes computed only from recorded transactions (nothing estimated or invented)."""
from datetime import time
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DeliveryAssignment, DemandRequest, Offer, SellerOrder
from ..utils import ist_to_utc


def platform_metrics(db: Session, include_demo: bool = True) -> dict:
    reqs = db.scalars(select(DemandRequest)).all()
    if not include_demo:
        reqs = [r for r in reqs if not r.is_demo]
    subs = db.scalars(select(SellerOrder)).all()
    if not include_demo:
        subs = [s for s in subs if not s.order.is_demo]
    offers = db.scalars(select(Offer).where(Offer.request_id.is_not(None))).all()

    closed_reqs = [r for r in reqs if r.status not in ("open", "offers_received")]
    matched = [r for r in reqs if r.status in ("offer_selected", "partially_fulfilled", "fulfilled")]
    resp_minutes: list[float] = []
    first_offer: dict[int, float] = {}
    for o in offers:
        if o.request and (include_demo or not o.request.is_demo):
            m = (o.created_at - o.request.created_at).total_seconds() / 60
            if m >= 0:
                first_offer[o.request_id] = min(first_offer.get(o.request_id, m), m)
                resp_minutes.append(m)
    delivered = [s for s in subs if s.status == "delivered"]
    on_time = 0
    timed = 0
    for s in delivered:
        if s.order.delivery_date and s.delivered_at:
            timed += 1
            if s.delivered_at <= ist_to_utc(s.order.delivery_date, s.order.window_end, default=time(23, 59)):
                on_time += 1
    assignments = db.scalars(select(DeliveryAssignment)).all()
    accepted = [a for a in assignments if a.accepted_at is not None]
    a_done = [a for a in accepted if a.status == "delivered"]
    qty_sold: dict[str, float] = {}
    for s in delivered:
        for i in s.items:
            key = f"{i.crop.name} ({i.unit})"
            qty_sold[key] = qty_sold.get(key, 0) + i.quantity

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    return {
        "requests_total": len(reqs),
        "requests_with_offers": len(first_offer),
        "requests_matched_pct": pct(len(matched), len(reqs)),
        "requests_closed": len(closed_reqs),
        "median_first_offer_minutes": round(median(first_offer.values()), 1) if first_offer else None,
        "median_offer_response_minutes": round(median(resp_minutes), 1) if resp_minutes else None,
        "suborders_total": len(subs),
        "successful_orders": len(delivered),
        "cancelled_or_declined": len([s for s in subs if s.status in ("cancelled", "farmer_declined")]),
        "disputed": len([s for s in subs if s.status == "disputed"]),
        "quantity_sold": {k: round(v, 2) for k, v in qty_sold.items()},
        "gmv_delivered": round(sum(s.goods_total for s in delivered), 2),
        "on_time_pct": pct(on_time, timed),
        "delivery_completion_pct": pct(len(a_done), len(accepted)),
        "farmer_decline_pct": pct(len([s for s in subs if s.status == "farmer_declined"]), len(subs)),
        "note": "Computed live from database records. Includes demo data unless include_demo=false.",
    }
