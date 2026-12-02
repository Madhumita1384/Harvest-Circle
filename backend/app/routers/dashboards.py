"""Role dashboards and the farmer demand-insight view — all computed from real records."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import (DemandRequest, GroupPurchase, InventoryBatch, Offer, Order, SellerOrder, User)
from ..security import require_consumer, require_farmer
from ..serializers import iso
from ..services.geo import haversine_km
from ..services.matching import farmer_reliability
from ..utils import today_ist

router = APIRouter(tags=["dashboards"])


@router.get("/farmer/dashboard")
def farmer_dashboard(user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    subs = db.scalars(select(SellerOrder).where(SellerOrder.farmer_id == user.id)).all()
    delivered = [s for s in subs if s.status == "delivered"]
    batches = db.scalars(select(InventoryBatch).where(InventoryBatch.farmer_id == user.id,
                                                      InventoryBatch.status.in_(["active", "sold_out"]))).all()
    month_ago = utcnow() - timedelta(days=30)
    by_day: dict[str, float] = defaultdict(float)
    for s in delivered:
        by_day[(s.delivered_at or s.created_at).date().isoformat()] += s.goods_total
    offers = db.scalars(select(Offer).where(Offer.farmer_id == user.id)).all()
    return {
        "pending_confirmations": len([s for s in subs if s.status == "farmer_confirmation_pending"]),
        "active_orders": len([s for s in subs if s.status in ("confirmed", "agent_assigned", "collected",
                                                              "out_for_delivery")]),
        "active_listings": len([b for b in batches if b.is_listed and b.status == "active"]),
        "inventory": [{"crop": b.crop.name, "available": b.quantity_available, "reserved": b.quantity_reserved,
                       "unit": b.unit} for b in batches],
        "earnings_total": round(sum(s.goods_total for s in delivered), 2),
        "earnings_30d": round(sum(s.goods_total for s in delivered if (s.delivered_at or s.created_at) >= month_ago), 2),
        "completed_sales": len(delivered),
        "earnings_by_day": [{"date": k, "amount": round(v, 2)} for k, v in sorted(by_day.items())],
        "open_offers": len([o for o in offers if o.status == "submitted"]),
        "offers_accepted": len([o for o in offers if o.status in ("selected", "confirmed")]),
        "reliability": farmer_reliability(db, user.id),
        "commission_note": "Platform commission is charged to the buyer; your earnings shown are the goods value "
                           "of delivered orders.",
    }


@router.get("/farmer/demand-insights")
def demand_insights(radius_km: float | None = Query(None, gt=0, le=100), user: User = Depends(require_farmer),
                    db: Session = Depends(get_db)):
    """Aggregated *actual* consumer demand around the farmer (requests + group purchases + recent orders)."""
    f = user.farmer
    radius = radius_km or max(f.service_radius_km, 25)
    today = today_ist()
    since = utcnow() - timedelta(days=30)
    by_crop: dict[str, dict] = defaultdict(lambda: {"requested_qty": 0.0, "unfulfilled_qty": 0.0, "requests": 0,
                                                    "group_qty": 0.0, "groups": 0, "ordered_30d": 0.0, "unit": "kg",
                                                    "upcoming": defaultdict(float), "budgets": []})
    for r in db.scalars(select(DemandRequest).where(DemandRequest.created_at >= since)):
        if haversine_km(f.lat, f.lng, r.lat, r.lng) > radius:
            continue
        c = by_crop[r.crop.name]
        c["unit"] = r.unit
        c["requests"] += 1
        c["requested_qty"] += r.quantity
        if r.status in ("open", "offers_received", "partially_fulfilled", "offer_selected", "expired"):
            c["unfulfilled_qty"] += max(r.quantity - r.quantity_confirmed, 0)
        if r.required_date >= today and r.status not in ("cancelled", "expired", "fulfilled"):
            c["upcoming"][r.required_date.isoformat()] += r.quantity - r.quantity_confirmed
        if r.budget_per_unit:
            c["budgets"].append(r.budget_per_unit)
    for g in db.scalars(select(GroupPurchase).where(GroupPurchase.created_at >= since)):
        if haversine_km(f.lat, f.lng, g.lat, g.lng) > radius:
            continue
        c = by_crop[g.crop.name]
        qty = sum(p.quantity for p in g.participants if p.status != "withdrawn")
        c["groups"] += 1
        c["group_qty"] += qty
        if g.fulfilment_date >= today and g.status in ("collecting", "offers_open"):
            c["upcoming"][g.fulfilment_date.isoformat()] += qty
            c["unfulfilled_qty"] += qty
    for o in db.scalars(select(Order).where(Order.created_at >= since)):
        if haversine_km(f.lat, f.lng, o.delivery_lat, o.delivery_lng) > radius:
            continue
        for s in o.suborders:
            if s.status in ("cancelled", "farmer_declined"):
                continue
            for i in s.items:
                by_crop[i.crop.name]["ordered_30d"] += i.quantity
    crops = []
    for name, c in by_crop.items():
        b = sorted(c.pop("budgets"))
        crops.append({"crop": name, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in c.items()
                                       if k != "upcoming"},
                      "median_budget": b[len(b) // 2] if b else None,
                      "upcoming": [{"date": d, "quantity": round(q, 2)} for d, q in sorted(c["upcoming"].items())]})
    crops.sort(key=lambda x: x["requested_qty"] + x["group_qty"], reverse=True)
    return {"radius_km": radius, "window_days": 30, "crops": crops,
            "source": "Live HarvestCircle consumer requests, group purchases and orders within the radius."}


@router.get("/consumer/dashboard")
def consumer_dashboard(user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    orders = db.scalars(select(Order).where(Order.consumer_id == user.id)).all()
    reqs = db.scalars(select(DemandRequest).where(DemandRequest.consumer_id == user.id)).all()
    now = utcnow()
    return {
        "active_orders": len([o for o in orders if o.status not in ("delivered", "cancelled")]),
        "delivered_orders": len([o for o in orders if o.status == "delivered"]),
        "open_requests": len([r for r in reqs if r.status in ("open", "offers_received")]),
        "offers_waiting": sum(len([o for o in r.offers if o.status == "submitted" and o.expires_at > now])
                              for r in reqs if r.status in ("open", "offers_received", "partially_fulfilled")),
        "total_spent": round(sum(o.total - o.refund_amount for o in orders if o.status == "delivered"), 2),
        "recent_requests": [{"id": r.id, "crop": r.crop.name, "quantity": r.quantity, "unit": r.unit,
                             "status": r.status, "required_date": iso(r.required_date),
                             "offers": len([o for o in r.offers if o.status == "submitted"])}
                            for r in sorted(reqs, key=lambda r: r.created_at, reverse=True)[:5]],
    }
