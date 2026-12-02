"""Mechanism B — direct purchase from confirmed-availability listings, plus farmer inventory management."""
from datetime import timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db, utcnow
from ..models import (Crop, CropVariety, DemandRequest, FarmerProfile, InventoryBatch, Order, Role, User)
from ..schemas import BatchIn, BatchUpdate, ListingOrderIn
from ..security import get_current_user, require_consumer, require_farmer
from ..serializers import batch_out, farmer_public, order_out
from ..services import orders as order_svc
from ..services.codes import short_code
from ..services.geo import haversine_km, within_box
from ..services.matching import farmer_reliability
from ..services.notifications import notify
from ..services.storage import store_image
from ..utils import resolve_target, today_ist

router = APIRouter(tags=["listings"])


@router.get("/listings")
def browse_listings(crop_id: int | None = None, q: str | None = Query(None, max_length=60),
                    lat: float | None = None, lng: float | None = None,
                    radius_km: float = Query(settings.default_search_radius_km, gt=0, le=settings.max_search_radius_km),
                    sort: str = Query("distance", pattern="^(distance|price|harvest)$"),
                    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    now = utcnow()
    stmt = (select(InventoryBatch).join(Crop).join(FarmerProfile).join(User, User.id == FarmerProfile.user_id)
            .where(InventoryBatch.is_listed.is_(True), InventoryBatch.status == "active",
                   InventoryBatch.valid_until >= now, User.is_active.is_(True)))
    if crop_id:
        stmt = stmt.where(InventoryBatch.crop_id == crop_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Crop.name.ilike(like), Crop.name_ta.ilike(like), FarmerProfile.village.ilike(like)))
    if lat is not None and lng is not None:
        stmt = stmt.where(*within_box(FarmerProfile.lat, FarmerProfile.lng, lat, lng, radius_km))
    rows = [b for b in db.scalars(stmt) if b.quantity_available > 0]
    if lat is not None and lng is not None:
        rows = [b for b in rows if haversine_km(b.farmer.lat, b.farmer.lng, lat, lng) <= radius_km]
    key = {"distance": (lambda b: haversine_km(b.farmer.lat, b.farmer.lng, lat, lng) if lat is not None else 0),
           "price": lambda b: b.price_per_unit, "harvest": lambda b: -b.harvest_date.toordinal()}[sort]
    rows.sort(key=key)
    total = len(rows)
    items = rows[(page - 1) * size: page * size]
    return {"items": [batch_out(b, lat, lng) for b in items], "total": total, "page": page, "size": size}


@router.get("/listings/{batch_id}")
def listing_detail(batch_id: int, lat: float | None = None, lng: float | None = None, db: Session = Depends(get_db)):
    b = db.get(InventoryBatch, batch_id)
    if not b or not b.is_listed:
        raise HTTPException(404, "Listing not found")
    d = batch_out(b, lat, lng)
    d["farmer"]["reliability"] = farmer_reliability(db, b.farmer_id)
    return d


@router.post("/listings/{batch_id}/order", status_code=201)
def order_from_listing(batch_id: int, data: ListingOrderIn, user: User = Depends(require_consumer),
                       db: Session = Depends(get_db)):
    if data.idempotency_key:
        existing = db.scalar(select(Order).where(Order.consumer_id == user.id,
                                                 Order.idempotency_key == data.idempotency_key))
        if existing:
            return order_out(existing, user)
    b = db.get(InventoryBatch, batch_id)
    if not b or not b.is_listed or b.status != "active" or b.valid_until < utcnow():
        raise HTTPException(404, "This listing is no longer available")
    if data.quantity < b.min_order_qty:
        raise HTTPException(422, f"Minimum order is {b.min_order_qty:g} {b.unit}")
    if data.fulfilment == "self_pickup" and b.fulfilment_mode == "platform_delivery":
        raise HTTPException(422, "This farmer does not offer farm pickup")
    if data.fulfilment == "delivery" and b.fulfilment_mode == "farm_pickup":
        raise HTTPException(422, "This listing is farm-pickup only")
    address, lat, lng, _ = resolve_target(db, user, data)
    line = order_svc.Line(farmer_id=b.farmer_id, crop_id=b.crop_id, variety_id=b.variety_id, quantity=data.quantity,
                          unit=b.unit, price_per_unit=b.price_per_unit, batch_id=b.id)
    # Stock is reserved atomically now (hold expires if the farmer does not confirm in time)
    order = order_svc.create_order(db, user, "listing", [line], address, lat, lng,
                                   data.delivery_date or today_ist(), data.window_start, data.window_end,
                                   data.fulfilment, idempotency_key=data.idempotency_key, reserve_now=True)
    db.commit()
    db.refresh(order)
    return order_out(order, user)


# ----- farmer inventory -----
@router.get("/farmer/inventory")
def my_inventory(include_closed: bool = False, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    stmt = select(InventoryBatch).where(InventoryBatch.farmer_id == user.id)
    if not include_closed:
        stmt = stmt.where(InventoryBatch.status.in_(["active", "paused", "sold_out"]))
    return [batch_out(b, owner=True) for b in db.scalars(stmt.order_by(InventoryBatch.created_at.desc()))]


@router.post("/farmer/inventory", status_code=201)
def add_batch(data: BatchIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    crop = db.get(Crop, data.crop_id)
    if not crop:
        raise HTTPException(404, "Crop not found")
    if data.variety_id and not db.scalar(select(CropVariety).where(CropVariety.id == data.variety_id,
                                                                   CropVariety.crop_id == crop.id)):
        raise HTTPException(422, "Variety does not belong to this crop")
    if data.valid_until <= utcnow():
        raise HTTPException(422, "Listing validity must be in the future")
    if data.is_harvested and data.harvest_date > today_ist():
        raise HTTPException(422, "A harvested batch cannot have a future harvest date")
    b = InventoryBatch(farmer_id=user.id, batch_code=short_code("B", 8), is_demo=user.is_demo, **data.model_dump())
    db.add(b)
    db.flush()
    if b.is_listed:
        _notify_waiting_consumers(db, b)
    db.commit()
    return batch_out(b, owner=True)


@router.patch("/farmer/inventory/{batch_id}")
def update_batch(batch_id: int, data: BatchUpdate, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    b = db.get(InventoryBatch, batch_id)
    if not b or b.farmer_id != user.id:
        raise HTTPException(404, "Batch not found")
    vals = data.model_dump(exclude_none=True)
    if "quantity_total" in vals and vals["quantity_total"] < b.quantity_reserved + b.quantity_sold:
        raise HTTPException(409, f"Quantity cannot go below reserved + sold ({b.quantity_reserved + b.quantity_sold:g})")
    if vals.get("min_order_qty", b.min_order_qty) > vals.get("quantity_total", b.quantity_total):
        raise HTTPException(422, "Smallest order cannot be more than the quantity you have")
    for k, v in vals.items():
        setattr(b, k, v)
    if b.status == "sold_out" and b.quantity_available > 0:
        b.status = "active"
    db.commit()
    db.refresh(b)
    return batch_out(b, owner=True)


@router.post("/uploads/image", status_code=201)
async def upload_image(file: UploadFile = File(...), user: User = Depends(require_farmer)):
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    return {"url": store_image(raw)}


# ----- discovery -----
@router.get("/farmers/nearby")
def nearby_farmers(lat: float, lng: float, radius_km: float = Query(25, gt=0, le=100), crop_id: int | None = None,
                   db: Session = Depends(get_db)):
    now = utcnow()
    farmers = db.scalars(select(FarmerProfile).join(User, User.id == FarmerProfile.user_id)
                         .where(User.is_active.is_(True),
                                *within_box(FarmerProfile.lat, FarmerProfile.lng, lat, lng, radius_km))).all()
    out = []
    for f in farmers:
        d = haversine_km(f.lat, f.lng, lat, lng)
        if d > radius_km:
            continue
        stmt = select(InventoryBatch).where(InventoryBatch.farmer_id == f.user_id, InventoryBatch.is_listed.is_(True),
                                            InventoryBatch.status == "active", InventoryBatch.valid_until >= now)
        if crop_id:
            stmt = stmt.where(InventoryBatch.crop_id == crop_id)
        listings = [b for b in db.scalars(stmt) if b.quantity_available > 0]
        grows = sorted({c.crop.name for c in f.crops})
        if crop_id and not listings and not any(c.crop_id == crop_id for c in f.crops):
            continue
        out.append({**farmer_public(f, lat, lng), "active_listings": len(listings),
                    "crops_listed": sorted({b.crop.name for b in listings}), "crops_grown": grows})
    out.sort(key=lambda x: x["distance_km"])
    return out


@router.get("/farmers/{farmer_id}")
def farmer_profile(farmer_id: int, db: Session = Depends(get_db)):
    f = db.get(FarmerProfile, farmer_id)
    if not f or not f.user.is_active:
        raise HTTPException(404, "Farmer not found")
    now = utcnow()
    listings = db.scalars(select(InventoryBatch).where(InventoryBatch.farmer_id == farmer_id,
                                                       InventoryBatch.is_listed.is_(True),
                                                       InventoryBatch.status == "active",
                                                       InventoryBatch.valid_until >= now)).all()
    return {**farmer_public(f), "bio": f.bio, "reliability": farmer_reliability(db, farmer_id),
            "crops_grown": sorted({c.crop.name for c in f.crops}),
            "listings": [batch_out(b) for b in listings if b.quantity_available > 0]}


def _notify_waiting_consumers(db: Session, b: InventoryBatch) -> None:
    """'Notify me when available' — alert open requests for this crop within their radius."""
    reqs = db.scalars(select(DemandRequest).where(DemandRequest.crop_id == b.crop_id,
                                                  DemandRequest.notify_when_available.is_(True),
                                                  DemandRequest.status.in_(["open", "offers_received"]),
                                                  DemandRequest.expires_at > utcnow())).all()
    for r in reqs:
        if haversine_km(r.lat, r.lng, b.farmer.lat, b.farmer.lng) <= r.search_radius_km:
            notify(db, r.consumer_id, "produce_available", f"{b.crop.name} now available nearby",
                   f"{b.farmer.user.name} listed {b.quantity_available:g} {b.unit} at ₹{b.price_per_unit:g}/{b.unit}.",
                   f"/consumer/listings/{b.id}")
