"""Mechanism A — consumer purchasing requests, farmer offers, ranked comparison and selection."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db, utcnow
from ..models import (Crop, DemandRequest, FarmerCrop, FarmerProfile, GroupPurchase, InventoryBatch, Offer, Order,
                      Role, User)
from ..schemas import OfferIn, RequestExpand, RequestIn, SelectOffersIn
from ..security import get_current_user, require_consumer, require_farmer
from ..serializers import offer_out, order_out, request_out
from ..services import orders as order_svc
from ..services.geo import haversine_km
from ..services.matching import as_dict, eligible_farmers, nearest_suppliers, rank_offers
from ..services.notifications import notify
from ..utils import ist_to_utc, resolve_target, today_ist

router = APIRouter(tags=["demand requests & offers"])


def _deadline(r: DemandRequest):
    return ist_to_utc(r.required_date, r.window_end)


def _match_and_notify(db: Session, r: DemandRequest, already: set[int] | None = None) -> list:
    elig = eligible_farmers(db, r.crop_id, r.quantity, r.lat, r.lng, r.search_radius_km, r.required_date,
                            r.allow_partial, exclude_user=r.consumer_id)
    r.eligible_farmer_count = len(elig)
    for e in elig:
        if already and e.farmer_id in already:
            continue
        win = f" before {r.window_end.strftime('%I:%M %p')}" if r.window_end else ""
        notify(db, e.farmer_id, "new_request", f"Request: {r.quantity:g} {r.unit} {r.crop.name}",
               f"A buyer {e.distance_km:.1f} km away needs it on {r.required_date:%d %b}{win}. Send an offer.",
               f"/farmer/requests/{r.id}", external=True)
    return elig


def _no_match_help(r: DemandRequest, db: Session | None = None) -> dict:
    nearest = nearest_suppliers(db, r.crop_id, r.lat, r.lng, exclude_user=r.consumer_id) if db else []
    return {"message": "No farmer near you has confirmed availability for this request yet.",
            "nearest": nearest,
            "options": [
                {"action": "expand_radius", "label": f"Search up to {min(r.search_radius_km * 2, 100):g} km",
                 "search_radius_km": min(r.search_radius_km * 2, 100)},
                {"action": "change_date", "label": "Choose a later delivery date"},
                {"action": "notify", "label": "Notify me when matching produce is listed"}]}


@router.post("/requests/preview")
def preview_request(data: RequestIn, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    """Check how many eligible farmers exist before posting — nothing is saved."""
    _, lat, lng, _ = resolve_target(db, user, data)
    elig = eligible_farmers(db, data.crop_id, data.quantity, lat, lng, data.search_radius_km, data.required_date,
                            data.allow_partial, exclude_user=user.id)
    out = {"eligible_count": len(elig),
           "farmers": [{"distance_km": e.distance_km, "can_cover_full": e.can_cover_full} for e in elig]}
    if not elig:
        out["nearest"] = nearest_suppliers(db, data.crop_id, lat, lng, exclude_user=user.id)
    return out


@router.post("/requests", status_code=201)
def create_request(data: RequestIn, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    crop = db.get(Crop, data.crop_id)
    if not crop:
        raise HTTPException(404, "Crop not found")
    if data.required_date < today_ist():
        raise HTTPException(422, "Required date cannot be in the past")
    if data.window_start and data.window_end and data.window_end <= data.window_start:
        raise HTTPException(422, "Delivery window end must be after start")
    deadline = ist_to_utc(data.required_date, data.window_end)
    if deadline <= utcnow():
        raise HTTPException(422, "The delivery window has already passed")
    address, lat, lng, hood = resolve_target(db, user, data)
    dup = db.scalar(select(DemandRequest).where(
        DemandRequest.consumer_id == user.id, DemandRequest.crop_id == data.crop_id,
        DemandRequest.required_date == data.required_date, DemandRequest.quantity == data.quantity,
        DemandRequest.status.in_(["open", "offers_received"]),
        DemandRequest.created_at >= utcnow() - timedelta(minutes=2)))
    if dup:  # double-submit guard
        return {"request": request_out(dup, user), "eligible_farmers": dup.eligible_farmer_count, "duplicate": True}
    r = DemandRequest(consumer_id=user.id, crop_id=data.crop_id, variety_id=data.variety_id, quantity=data.quantity,
                      unit=data.unit, budget_per_unit=data.budget_per_unit, required_date=data.required_date,
                      window_start=data.window_start, window_end=data.window_end,
                      fulfilment_preference=data.fulfilment_preference, allow_partial=data.allow_partial,
                      search_radius_km=data.search_radius_km, address_line=address, lat=lat, lng=lng,
                      neighbourhood=data.neighbourhood or hood, notes=data.notes,
                      notify_when_available=data.notify_when_available, expires_at=deadline, is_demo=user.is_demo)
    db.add(r)
    db.flush()
    db.refresh(r)
    elig = _match_and_notify(db, r)
    db.commit()
    out = {"request": request_out(r, user), "eligible_farmers": len(elig)}
    if not elig:
        out["no_match"] = _no_match_help(r, db)
    return out


@router.get("/requests/mine")
def my_requests(user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    rows = db.scalars(select(DemandRequest).where(DemandRequest.consumer_id == user.id)
                      .order_by(DemandRequest.created_at.desc())).all()
    return [request_out(r, user) for r in rows]


def _get_request_for(db: Session, request_id: int, user: User) -> DemandRequest:
    r = db.get(DemandRequest, request_id)
    if not r:
        raise HTTPException(404, "Request not found")
    if user.role == Role.consumer and r.consumer_id != user.id:
        raise HTTPException(403, "Not your request")
    if user.role == Role.farmer and haversine_km(user.farmer.lat, user.farmer.lng, r.lat, r.lng) > r.search_radius_km:
        raise HTTPException(403, "This request is outside your area")
    if user.role == Role.agent:
        raise HTTPException(403, "Not permitted")
    return r


@router.get("/requests/{request_id}")
def get_request(request_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = _get_request_for(db, request_id, user)
    d = request_out(r, user)
    if user.role == Role.farmer:
        mine = next((o for o in r.offers if o.farmer_id == user.id and o.status not in ("withdrawn",)), None)
        d["my_offer"] = offer_out(mine) if mine else None
        d["distance_km"] = round(haversine_km(user.farmer.lat, user.farmer.lng, r.lat, r.lng), 1)
    return d


@router.get("/requests/{request_id}/offers")
def compare_offers(request_id: int, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    """Offer comparison with transparent ranking factors. Never auto-selects."""
    r = _get_request_for(db, request_id, user)
    now = utcnow()
    live = [o for o in r.offers if o.status == "submitted" and o.expires_at > now]
    others = [o for o in r.offers if o not in live]
    ranking = {x["offer_id"]: x for x in rank_offers(db, live, r.lat, r.lng, r.quantity - r.quantity_confirmed,
                                                     _deadline(r), r.search_radius_km)}
    return {"request": request_out(r, user),
            "ranking_explanation": "Score (0–100) = weighted mix of price, distance, quantity coverage, "
                                   "fulfilment time vs. your deadline, farmer reliability and a small boost for "
                                   "small & marginal farmers. You choose — nothing is selected automatically.",
            "offers": sorted([{**offer_out(o, r.lat, r.lng), "ranking": ranking[o.id]} for o in live],
                             key=lambda x: x["ranking"]["rank"]),
            "inactive_offers": [offer_out(o, r.lat, r.lng) for o in others],
            "nearest": nearest_suppliers(db, r.crop_id, r.lat, r.lng, exclude_user=r.consumer_id)
            if not live and r.eligible_farmer_count == 0 else []}


@router.post("/requests/{request_id}/select", status_code=201)
def select_offers(request_id: int, data: SelectOffersIn, user: User = Depends(require_consumer),
                  db: Session = Depends(get_db)):
    r = _get_request_for(db, request_id, user)
    if data.idempotency_key:
        existing = db.scalar(select(Order).where(Order.consumer_id == user.id,
                                                 Order.idempotency_key == data.idempotency_key))
        if existing:
            return order_out(existing, user)
    if r.status in ("cancelled", "expired", "fulfilled"):
        raise HTTPException(409, f"Request is {r.status}")
    if len(data.selections) > 1 and not r.allow_partial:
        raise HTTPException(422, "This request does not allow splitting between farmers")
    now = utcnow()
    remaining = r.quantity - sum(o.quantity_selected for o in r.offers if o.status in ("selected", "confirmed"))
    total_sel = sum(s.quantity for s in data.selections)
    if total_sel > remaining + 1e-6:
        raise HTTPException(422, f"You selected {total_sel:g} but only {remaining:g} {r.unit} is still needed")
    lines = []
    seen = set()
    for s in data.selections:
        o = db.get(Offer, s.offer_id)
        if not o or o.request_id != r.id:
            raise HTTPException(404, f"Offer {s.offer_id} not found for this request")
        if o.id in seen:
            raise HTTPException(422, "Duplicate offer in selection")
        seen.add(o.id)
        if o.status != "submitted" or o.expires_at <= now:
            raise HTTPException(409, f"Offer from {o.farmer.user.name} is no longer available ({o.status})")
        if s.quantity > o.quantity_offered + 1e-6:
            raise HTTPException(422, f"{o.farmer.user.name} offered only {o.quantity_offered:g} {o.unit}")
        o.status = "selected"
        o.quantity_selected = s.quantity
        lines.append(order_svc.Line(farmer_id=o.farmer_id, crop_id=o.crop_id, variety_id=o.variety_id,
                                    quantity=s.quantity, unit=o.unit, price_per_unit=o.price_per_unit,
                                    offer_id=o.id, batch_id=o.batch_id))
    order = order_svc.create_order(db, user, "request", lines, r.address_line, r.lat, r.lng, r.required_date,
                                   r.window_start, r.window_end, r.fulfilment_preference, request_id=r.id,
                                   idempotency_key=data.idempotency_key)
    r.status = "offer_selected" if r.quantity_confirmed == 0 else "partially_fulfilled"
    db.commit()
    db.refresh(order)
    return order_out(order, user)


@router.post("/requests/{request_id}/cancel")
def cancel_request(request_id: int, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    r = _get_request_for(db, request_id, user)
    if r.status not in ("open", "offers_received"):
        raise HTTPException(409, "Cancel the related order instead — offers have already been selected")
    r.status = "cancelled"
    for o in r.offers:
        if o.status == "submitted":
            o.status = "rejected"
            notify(db, o.farmer_id, "request_cancelled", "Buyer cancelled a request",
                   f"The {r.crop.name} request you offered on was cancelled.", None)
    db.commit()
    return request_out(r, user)


@router.post("/requests/{request_id}/expand")
def expand_request(request_id: int, data: RequestExpand, user: User = Depends(require_consumer),
                   db: Session = Depends(get_db)):
    """No-match recovery: widen radius and/or change date/time, then re-run matching."""
    r = _get_request_for(db, request_id, user)
    if r.status not in ("open", "offers_received", "expired"):
        raise HTTPException(409, f"Request is {r.status}")
    before = {e.farmer_id for e in eligible_farmers(db, r.crop_id, r.quantity, r.lat, r.lng, r.search_radius_km,
                                                    r.required_date, r.allow_partial, r.consumer_id)}
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(r, k, v)
    if r.required_date < today_ist():
        raise HTTPException(422, "Required date cannot be in the past")
    r.expires_at = _deadline(r)
    if r.status == "expired":
        r.status = "open"
    elig = _match_and_notify(db, r, already=before)
    db.commit()
    out = {"request": request_out(r, user), "eligible_farmers": len(elig)}
    if not elig:
        out["no_match"] = _no_match_help(r, db)
    return out


# ---------------- farmer side ----------------
@router.get("/farmer/requests")
def incoming_requests(user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    """Open consumer requests this farmer is eligible for (within the buyer's radius; crop grown or in stock)."""
    f = user.farmer
    now = utcnow()
    my_crops = {c.crop_id for c in f.crops} | {b.crop_id for b in db.scalars(
        select(InventoryBatch).where(InventoryBatch.farmer_id == user.id, InventoryBatch.status == "active"))}
    rows = db.scalars(select(DemandRequest).where(DemandRequest.status.in_(["open", "offers_received",
                                                                            "partially_fulfilled", "offer_selected"]),
                                                  DemandRequest.expires_at > now,
                                                  DemandRequest.consumer_id != user.id)
                      .order_by(DemandRequest.required_date)).all()
    out = []
    for r in rows:
        d = haversine_km(f.lat, f.lng, r.lat, r.lng)
        if d > r.search_radius_km or r.crop_id not in my_crops:
            continue
        mine = next((o for o in r.offers if o.farmer_id == user.id and o.status != "withdrawn"), None)
        remaining = r.quantity - r.quantity_confirmed
        if remaining <= 0 and not mine:
            continue
        out.append({**request_out(r, user), "distance_km": round(d, 1), "remaining_quantity": remaining,
                    "my_offer": offer_out(mine) if mine else None})
    return out


@router.post("/offers", status_code=201)
def submit_offer(data: OfferIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    f = user.farmer
    now = utcnow()
    if data.request_id:
        target = db.get(DemandRequest, data.request_id)
        if not target or target.status not in ("open", "offers_received", "partially_fulfilled", "offer_selected") \
                or target.expires_at <= now:
            raise HTTPException(409, "This request is no longer accepting offers")
        if haversine_km(f.lat, f.lng, target.lat, target.lng) > target.search_radius_km:
            raise HTTPException(403, "This request is outside your area")
        crop_id, variety_id, unit = target.crop_id, target.variety_id, target.unit
        deadline = _deadline(target)
        if data.estimated_fulfilment_at > deadline:
            raise HTTPException(422, "Estimated fulfilment is after the buyer's deadline")
        max_qty = target.quantity - target.quantity_confirmed
        existing_q = select(Offer).where(Offer.request_id == target.id, Offer.farmer_id == user.id,
                                         Offer.status == "submitted")
    else:
        target = db.get(GroupPurchase, data.group_id)
        if not target or target.status not in ("collecting", "offers_open") or target.offer_deadline <= now:
            raise HTTPException(409, "This group purchase is not accepting offers")
        if haversine_km(f.lat, f.lng, target.lat, target.lng) > target.farmer_radius_km:
            raise HTTPException(403, "This group is outside your area")
        crop_id, variety_id, unit = target.crop_id, target.variety_id, target.unit
        deadline = ist_to_utc(target.fulfilment_date, target.window_end)
        max_qty = sum(p.quantity for p in target.participants if p.status != "withdrawn")
        existing_q = select(Offer).where(Offer.group_id == target.id, Offer.farmer_id == user.id,
                                         Offer.status == "submitted")
    if data.quantity_offered > max_qty + 1e-6:
        raise HTTPException(422, f"Offer quantity exceeds what is still needed ({max_qty:g} {unit})")
    if data.batch_id:
        b = db.get(InventoryBatch, data.batch_id)
        if not b or b.farmer_id != user.id or b.crop_id != crop_id:
            raise HTTPException(422, "Batch must be your own stock of the requested crop")
        if b.unit != unit:
            raise HTTPException(422, f"Batch unit '{b.unit}' differs from requested unit '{unit}'")
        if b.quantity_available < data.quantity_offered:
            raise HTTPException(409, f"Batch has only {b.quantity_available:g} {b.unit} available")
    expires = data.expires_at or min(now + timedelta(hours=settings.offer_default_validity_hours), deadline)
    if expires <= now:
        raise HTTPException(422, "Offer expiry must be in the future")
    o = db.scalar(existing_q)
    if o:  # one live offer per farmer per request: revise it
        for k in ("quantity_offered", "price_per_unit", "harvest_date", "estimated_fulfilment_at", "note",
                  "batch_id"):
            setattr(o, k, getattr(data, k))
        o.expires_at = expires
    else:
        o = Offer(farmer_id=user.id, request_id=data.request_id, group_id=data.group_id, batch_id=data.batch_id,
                  crop_id=crop_id, variety_id=variety_id, unit=unit, quantity_offered=data.quantity_offered,
                  price_per_unit=data.price_per_unit, harvest_date=data.harvest_date,
                  estimated_fulfilment_at=data.estimated_fulfilment_at, expires_at=expires, note=data.note,
                  is_demo=user.is_demo)
        db.add(o)
    db.flush()
    if data.request_id:
        if target.status == "open":
            target.status = "offers_received"
        notify(db, target.consumer_id, "new_offer", f"New offer for your {target.crop.name} request",
               f"{user.name}: {o.quantity_offered:g} {unit} at ₹{o.price_per_unit:g}/{unit}. Compare offers.",
               f"/consumer/requests/{target.id}")
    else:
        for p in target.participants:
            if p.status == "joined":
                notify(db, p.consumer_id, "group_offer", f"New farmer offer for group '{target.title}'",
                       f"₹{o.price_per_unit:g}/{unit} for up to {o.quantity_offered:g} {unit}.",
                       f"/consumer/groups/{target.id}")
    db.commit()
    db.refresh(o)
    return offer_out(o)


@router.get("/farmer/offers")
def my_offers(user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    rows = db.scalars(select(Offer).where(Offer.farmer_id == user.id).order_by(Offer.created_at.desc())).all()
    return [offer_out(o) for o in rows]


@router.post("/offers/{offer_id}/withdraw")
def withdraw_offer(offer_id: int, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    o = db.get(Offer, offer_id)
    if not o or o.farmer_id != user.id:
        raise HTTPException(404, "Offer not found")
    if o.status != "submitted":
        raise HTTPException(409, "Only unselected offers can be withdrawn; decline the order instead")
    o.status = "withdrawn"
    if o.request:
        order_svc._reopen_request(db, o.request_id)
    db.commit()
    return offer_out(o)
