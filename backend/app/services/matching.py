"""Farmer–consumer matching (rule-based, explainable — no ML needed here).

1. Eligibility filter: crop, geography (radius), declared/actual availability, quantity, deadline.
2. Ranking: configurable weighted score of price, distance, quantity coverage, fulfilment time,
   reliability and a small, disclosed boost for small & marginal farmers. Every factor is returned so the
   UI can show *why* an offer ranks where it does. Ranking never auto-selects or charges anything.
"""
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import utcnow
from ..models import FarmerCrop, FarmerProfile, InventoryBatch, Offer, Review, SellerOrder, User
from .geo import haversine_km, within_box


@dataclass
class EligibleFarmer:
    farmer_id: int
    name: str
    distance_km: float
    stock_available: float  # harvested stock in active batches
    declared_capacity: float | None
    can_cover_full: bool
    reasons: list[str] = field(default_factory=list)


def eligible_farmers(db: Session, crop_id: int, quantity: float, lat: float, lng: float, radius_km: float,
                     required_date: date, allow_partial: bool, exclude_user: int | None = None
                     ) -> list[EligibleFarmer]:
    now = utcnow()
    q = (select(FarmerProfile).join(User, User.id == FarmerProfile.user_id)
         .where(User.is_active.is_(True), *within_box(FarmerProfile.lat, FarmerProfile.lng, lat, lng, radius_km)))
    out: list[EligibleFarmer] = []
    for fp in db.scalars(q):
        if fp.user_id == exclude_user:
            continue
        d = haversine_km(fp.lat, fp.lng, lat, lng)
        if d > radius_km:
            continue
        stock = db.scalar(select(func.coalesce(func.sum(
            InventoryBatch.quantity_total - InventoryBatch.quantity_reserved - InventoryBatch.quantity_sold), 0))
            .where(InventoryBatch.farmer_id == fp.user_id, InventoryBatch.crop_id == crop_id,
                   InventoryBatch.status == "active", InventoryBatch.valid_until >= now)) or 0.0
        stock = float(stock)
        declared = db.scalars(select(FarmerCrop).where(FarmerCrop.farmer_id == fp.user_id,
                                                         FarmerCrop.crop_id == crop_id)).all()
        reasons = []
        decl_cap = None
        decl_ok = False
        for fc in declared:
            in_window = ((fc.available_from is None or fc.available_from <= required_date) and
                         (fc.available_until is None or fc.available_until >= required_date))
            ready_by = now + timedelta(hours=fc.lead_time_hours)
            if in_window and ready_by.date() <= required_date:
                decl_ok = True
                decl_cap = max(decl_cap or 0, fc.weekly_capacity or 0) or None
        if stock > 0:
            reasons.append(f"has {stock:g} in harvested stock")
        if decl_ok:
            reasons.append("declared this crop as available on the required date")
        if stock <= 0 and not decl_ok:
            continue
        capacity = max(stock, decl_cap or 0) if (decl_cap or stock) else None
        full = capacity is None or capacity >= quantity  # unknown declared capacity: let farmer decide
        if not full and not allow_partial:
            continue
        reasons.append(f"{d:.1f} km away")
        out.append(EligibleFarmer(fp.user_id, fp.user.name, round(d, 2), round(stock, 2), decl_cap, full, reasons))
    out.sort(key=lambda e: e.distance_km)
    return out


def nearest_suppliers(db: Session, crop_id: int, lat: float, lng: float, limit: int = 3,
                      exclude_user: int | None = None) -> list[dict]:
    """Closest farmers anywhere who have this crop in stock or declare growing it — used to explain a no-match
    ("nearest farmer is 157 km away") instead of silently showing nothing."""
    now = utcnow()
    stock_farmers = {fid for (fid,) in db.execute(
        select(InventoryBatch.farmer_id).where(InventoryBatch.crop_id == crop_id, InventoryBatch.status == "active",
                                               InventoryBatch.valid_until >= now))}
    grow_farmers = {fid for (fid,) in db.execute(select(FarmerCrop.farmer_id).where(FarmerCrop.crop_id == crop_id))}
    out = []
    for fid in stock_farmers | grow_farmers:
        if fid == exclude_user:
            continue
        fp = db.get(FarmerProfile, fid)
        if not fp or not fp.user.is_active:
            continue
        out.append({"name": fp.user.name, "village": fp.village, "district": fp.district,
                    "distance_km": round(haversine_km(fp.lat, fp.lng, lat, lng), 1), "has_stock": fid in stock_farmers})
    return sorted(out, key=lambda x: x["distance_km"])[:limit]


def farmer_reliability(db: Session, farmer_id: int) -> dict:
    """Bayesian-smoothed reliability from actual history (prior = 4 successes in 5 for new farmers)."""
    subs = db.scalars(select(SellerOrder).where(SellerOrder.farmer_id == farmer_id,
                                                SellerOrder.status.in_(["delivered", "farmer_declined",
                                                                        "cancelled", "disputed"]))).all()
    delivered = sum(1 for s in subs if s.status == "delivered")
    failed = sum(1 for s in subs if s.status in ("farmer_declined", "disputed") or
                 (s.status == "cancelled" and s.cancel_reason and "farmer" in (s.cancel_reason or "").lower()))
    rating_avg, rating_n = db.execute(select(func.avg(Review.rating), func.count(Review.id))
                                      .where(Review.farmer_id == farmer_id)).one()
    rating_avg = float(rating_avg) if rating_avg is not None else None  # PostgreSQL AVG returns Decimal
    fulfil = (delivered + 4) / (delivered + failed + 5)
    rating_component = ((rating_avg or 4.0) * rating_n + 4.0 * 3) / (rating_n + 3) / 5
    score = 0.6 * fulfil + 0.4 * rating_component
    return {"score": round(score, 3), "completed_orders": delivered, "failed_orders": failed,
            "rating_avg": round(float(rating_avg), 2) if rating_avg else None, "rating_count": rating_n,
            "is_new": delivered + failed < 3}


def rank_offers(db: Session, offers: list[Offer], lat: float, lng: float, requested_qty: float,
                deadline: datetime | None, radius_km: float | None = None) -> list[dict]:
    if not offers:
        return []
    w = {"price": settings.rank_w_price, "distance": settings.rank_w_distance,
         "quantity": settings.rank_w_quantity, "time": settings.rank_w_time,
         "reliability": settings.rank_w_reliability, "smallholder": settings.rank_w_smallholder}
    prices = [o.price_per_unit for o in offers]
    dists = {o.id: haversine_km(o.farmer.lat, o.farmer.lng, lat, lng) for o in offers}
    pmin, pmax = min(prices), max(prices)
    # distance is scored against the buyer's search radius (not the farthest offer), so a single nearby
    # offer is not penalised
    dmax = max(radius_km or 0, max(dists.values()), 1.0)
    ranked = []
    for o in offers:
        rel = farmer_reliability(db, o.farmer_id)
        f_price = 1.0 if pmax == pmin else (pmax - o.price_per_unit) / (pmax - pmin)
        f_dist = 1 - dists[o.id] / dmax if dmax > 0 else 1.0
        f_qty = min(o.quantity_offered / requested_qty, 1.0) if requested_qty else 1.0
        if deadline:
            slack_h = (deadline - o.estimated_fulfilment_at).total_seconds() / 3600
            f_time = 1.0 if slack_h >= 6 else max(0.0, slack_h / 6) if slack_h >= 0 else 0.0
        else:
            f_time = 1.0
        f_small = 1.0 if o.farmer.is_small_marginal else 0.0
        factors = {"price": f_price, "distance": f_dist, "quantity": f_qty, "time": f_time,
                   "reliability": rel["score"], "smallholder": f_small}
        score = sum(w[k] * v for k, v in factors.items()) / sum(w.values())
        ranked.append({"offer_id": o.id, "score": round(score * 100, 1),
                       "factors": {k: round(v, 3) for k, v in factors.items()}, "weights": w,
                       "distance_km": round(dists[o.id], 2), "reliability": rel,
                       "meets_deadline": f_time > 0})
    ranked.sort(key=lambda r: r["score"], reverse=True)
    for i, r in enumerate(ranked):
        r["rank"] = i + 1
    return ranked


def as_dict(e: EligibleFarmer) -> dict:
    return asdict(e)
