"""Explicit output serializers. Personal data (phone numbers, exact addresses) is included only when the
viewer has an active transactional need for it — see `order_detail`."""
from datetime import date, datetime, time

from .models import (Crop, DeliveryAssignment, DemandRequest, FarmerProfile, GroupPurchase, InventoryBatch, Offer,
                     Order, SellerOrder, User)
from .services.geo import haversine_km


def iso(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat() + "Z"  # all stored datetimes are UTC
    if isinstance(v, (date, time)):
        return v.isoformat()
    return v


def user_out(u: User) -> dict:
    d = {"id": u.id, "role": u.role.value, "name": u.name, "phone": u.phone, "email": u.email,
         "is_active": u.is_active, "is_demo": u.is_demo, "preferred_language": u.preferred_language,
         "created_at": iso(u.created_at)}
    if u.farmer:
        d["farmer"] = farmer_private(u.farmer)
    if u.agent:
        a = u.agent
        d["agent"] = {"vehicle_type": a.vehicle_type, "vehicle_reg_no": a.vehicle_reg_no,
                      "operating_area": a.operating_area, "base_lat": a.base_lat, "base_lng": a.base_lng,
                      "approval_status": a.approval_status.value, "is_available": a.is_available}
    if u.role.value == "consumer":
        d["addresses"] = [address_out(x) for x in u.addresses]
    return d


def farmer_private(f: FarmerProfile) -> dict:
    return {"farm_name": f.farm_name, "farm_address": f.farm_address, "village": f.village,
            "district": f.district, "state": f.state, "pincode": f.pincode, "lat": f.lat, "lng": f.lng,
            "location_source": f.location_source.value, "land_size_acres": f.land_size_acres,
            "is_small_marginal": f.is_small_marginal, "service_radius_km": f.service_radius_km, "bio": f.bio}


def farmer_public(f: FarmerProfile, lat: float | None = None, lng: float | None = None) -> dict:
    """Public farmer card: village-level location only, approximate distance, no phone/exact address."""
    d = {"id": f.user_id, "name": f.user.name, "farm_name": f.farm_name, "village": f.village,
         "district": f.district, "state": f.state, "is_small_marginal": f.is_small_marginal,
         "approx_lat": round(f.lat, 2), "approx_lng": round(f.lng, 2), "is_demo": f.user.is_demo}
    if lat is not None and lng is not None:
        d["distance_km"] = round(haversine_km(f.lat, f.lng, lat, lng), 1)
    return d


def address_out(a) -> dict:
    return {"id": a.id, "label": a.label, "address_line": a.address_line, "neighbourhood": a.neighbourhood,
            "city": a.city, "pincode": a.pincode, "lat": a.lat, "lng": a.lng,
            "location_source": a.location_source.value, "is_default": a.is_default}


def crop_out(c: Crop) -> dict:
    return {"id": c.id, "name": c.name, "name_ta": c.name_ta, "category": c.category,
            "default_unit": c.default_unit, "agmarknet_name": c.agmarknet_name,
            "varieties": [{"id": v.id, "name": v.name} for v in c.varieties]}


def batch_out(b: InventoryBatch, lat: float | None = None, lng: float | None = None, owner: bool = False) -> dict:
    d = {"id": b.id, "batch_code": b.batch_code, "crop": {"id": b.crop.id, "name": b.crop.name,
                                                          "name_ta": b.crop.name_ta},
         "variety": b.variety.name if b.variety else None, "variety_id": b.variety_id, "unit": b.unit,
         "quantity_available": b.quantity_available, "price_per_unit": b.price_per_unit,
         "harvest_date": iso(b.harvest_date), "is_harvested": b.is_harvested, "valid_until": iso(b.valid_until),
         "fulfilment_mode": b.fulfilment_mode, "min_order_qty": b.min_order_qty, "description": b.description,
         "photo_url": b.photo_url, "status": b.status, "is_listed": b.is_listed, "is_demo": b.is_demo,
         "farmer": farmer_public(b.farmer, lat, lng), "created_at": iso(b.created_at)}
    if owner:
        d.update(quantity_total=b.quantity_total, quantity_reserved=b.quantity_reserved,
                 quantity_sold=b.quantity_sold)
    return d


def request_out(r: DemandRequest, viewer: User | None = None) -> dict:
    owner = viewer is not None and (viewer.id == r.consumer_id or viewer.role.value == "admin")
    d = {"id": r.id, "crop": {"id": r.crop.id, "name": r.crop.name, "name_ta": r.crop.name_ta},
         "variety": r.variety.name if r.variety else None, "variety_id": r.variety_id,
         "quantity": r.quantity, "unit": r.unit, "budget_per_unit": r.budget_per_unit,
         "required_date": iso(r.required_date), "window_start": iso(r.window_start),
         "window_end": iso(r.window_end), "fulfilment_preference": r.fulfilment_preference,
         "allow_partial": r.allow_partial, "search_radius_km": r.search_radius_km,
         "neighbourhood": r.neighbourhood, "status": r.status, "quantity_confirmed": r.quantity_confirmed,
         "eligible_farmer_count": r.eligible_farmer_count, "notes": r.notes, "expires_at": iso(r.expires_at),
         "created_at": iso(r.created_at), "is_demo": r.is_demo,
         "offer_count": len([o for o in r.offers if o.status not in ("withdrawn", "expired")])}
    if owner:
        d.update(address_line=r.address_line, lat=r.lat, lng=r.lng,
                 notify_when_available=r.notify_when_available)
    else:  # farmers see only the approximate area of the buyer
        d.update(approx_lat=round(r.lat, 2), approx_lng=round(r.lng, 2))
    return d


def offer_out(o: Offer, lat: float | None = None, lng: float | None = None) -> dict:
    return {"id": o.id, "request_id": o.request_id, "group_id": o.group_id, "batch_id": o.batch_id,
            "crop": o.crop.name, "variety": o.variety.name if o.variety else None, "unit": o.unit,
            "quantity_offered": o.quantity_offered, "quantity_selected": o.quantity_selected,
            "price_per_unit": o.price_per_unit, "harvest_date": iso(o.harvest_date),
            "estimated_fulfilment_at": iso(o.estimated_fulfilment_at), "expires_at": iso(o.expires_at),
            "note": o.note, "status": o.status, "created_at": iso(o.created_at), "is_demo": o.is_demo,
            "farmer": farmer_public(o.farmer, lat, lng)}


def group_out(g: GroupPurchase, viewer: User | None = None) -> dict:
    active = [p for p in g.participants if p.status != "withdrawn"]
    total = round(sum(p.quantity for p in active), 2)
    d = {"id": g.id, "code": g.code, "title": g.title,
         "crop": {"id": g.crop.id, "name": g.crop.name, "name_ta": g.crop.name_ta},
         "variety": g.variety.name if g.variety else None, "unit": g.unit, "neighbourhood": g.neighbourhood,
         "lat": round(g.lat, 3), "lng": round(g.lng, 3), "join_radius_km": g.join_radius_km,
         "farmer_radius_km": g.farmer_radius_km, "target_quantity": g.target_quantity,
         "min_participants": g.min_participants, "min_total_quantity": g.min_total_quantity,
         "join_deadline": iso(g.join_deadline), "offer_deadline": iso(g.offer_deadline),
         "fulfilment_date": iso(g.fulfilment_date), "window_start": iso(g.window_start),
         "window_end": iso(g.window_end), "status": g.status, "participant_count": len(active),
         "total_quantity": total, "minimums_met": len(active) >= g.min_participants and total >= g.min_total_quantity,
         "creator_id": g.creator_id, "is_demo": g.is_demo,
         "price_ceiling_median": _median([p.max_price_per_unit for p in active]),
         "offer_count": len([o for o in g.offers if o.status in ("submitted", "selected", "confirmed")]),
         "best_offer_price": min([o.price_per_unit for o in g.offers if o.status == "submitted"], default=None)}
    if viewer is not None:
        mine = next((p for p in g.participants if p.consumer_id == viewer.id), None)
        d["my_participation"] = None if not mine else {
            "quantity": mine.quantity, "max_price_per_unit": mine.max_price_per_unit, "status": mine.status,
            "quantity_allocated": mine.quantity_allocated}
        d["is_creator"] = viewer.id == g.creator_id
    return d


def _median(xs):
    if not xs:
        return None
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else round((s[n // 2 - 1] + s[n // 2]) / 2, 2)


def suborder_out(s: SellerOrder, viewer: User) -> dict:
    role = viewer.role.value
    is_consumer = viewer.id == s.order.consumer_id
    is_farmer = viewer.id == s.farmer_id
    a: DeliveryAssignment | None = s.assignment
    is_agent = a is not None and a.agent_id == viewer.id
    active = s.status not in ("delivered", "cancelled", "farmer_declined")
    d = {"id": s.id, "order_id": s.order_id, "order_code": s.order.order_code, "status": s.status,
         "goods_total": s.goods_total, "delivery_fee": s.delivery_fee, "distance_km": s.distance_km,
         "confirm_deadline": iso(s.confirm_deadline), "cancel_reason": s.cancel_reason,
         "created_at": iso(s.created_at), "confirmed_at": iso(s.confirmed_at),
         "collected_at": iso(s.collected_at), "delivered_at": iso(s.delivered_at),
         "farmer": farmer_public(s.farmer), "offer_id": s.offer_id,
         "items": [{"id": i.id, "crop": i.crop.name, "crop_ta": i.crop.name_ta,
                    "variety": i.variety.name if i.variety else None, "quantity": i.quantity, "unit": i.unit,
                    "price_per_unit": i.price_per_unit, "line_total": i.line_total,
                    "batch_code": i.batch.batch_code if i.batch else None} for i in s.items],
         "fulfilment_preference": s.order.fulfilment_preference,
         "delivery_date": iso(s.order.delivery_date), "window_start": iso(s.order.window_start),
         "window_end": iso(s.order.window_end)}
    if is_consumer and s.status in ("confirmed", "agent_assigned", "collected", "out_for_delivery"):
        d["delivery_otp"] = s.delivery_otp  # consumer shares this only at hand-over
    if is_farmer and s.status in ("confirmed", "agent_assigned"):
        d["pickup_qr_token"] = s.pickup_qr_token
    if is_farmer or role == "admin":
        d["consumer"] = {"name": s.order.consumer.name,
                         "area": s.order.delivery_address.split(",")[-1].strip() if s.order.delivery_address else None}
    if (is_agent and active) or role == "admin" or (is_consumer and active and s.status != "farmer_confirmation_pending"):
        d["pickup"] = {"lat": s.farmer.lat, "lng": s.farmer.lng, "address": s.farmer.farm_address,
                       "village": s.farmer.village, "farmer_phone": s.farmer.user.phone if (is_agent or role == "admin") else None}
    if (is_agent and active) or role == "admin":
        d["dropoff"] = {"lat": s.order.delivery_lat, "lng": s.order.delivery_lng,
                        "address": s.order.delivery_address, "consumer_name": s.order.consumer.name,
                        "consumer_phone": s.order.consumer.phone}
    if a:
        d["assignment"] = {"id": a.id, "status": a.status, "agent_name": a.agent.name if a.agent else None,
                           "agent_phone": a.agent.phone if (a.agent and is_consumer and active) else None,
                           "agent_fee": a.agent_fee if (is_agent or role == "admin") else None,
                           "tracking_active": a.tracking_active, "last_lat": a.last_lat, "last_lng": a.last_lng,
                           "last_location_at": iso(a.last_location_at), "accepted_at": iso(a.accepted_at),
                           "picked_up_at": iso(a.picked_up_at), "delivered_at": iso(a.delivered_at),
                           "assigned_by_admin": a.assigned_by_admin}
    return d


def order_out(o: Order, viewer: User, events=None) -> dict:
    subs = o.suborders
    if viewer.role.value == "farmer":
        subs = [s for s in subs if s.farmer_id == viewer.id]
    elif viewer.role.value == "agent":
        subs = [s for s in subs if s.assignment and s.assignment.agent_id == viewer.id]
    d = {"id": o.id, "order_code": o.order_code, "source": o.source, "status": o.status,
         "request_id": o.request_id, "group_id": o.group_id, "payment_method": o.payment_method,
         "payment_status": o.payment_status, "goods_total": o.goods_total, "delivery_fee": o.delivery_fee,
         "platform_fee": o.platform_fee, "total": o.total, "refund_amount": o.refund_amount,
         "delivery_date": iso(o.delivery_date), "window_start": iso(o.window_start),
         "window_end": iso(o.window_end), "fulfilment_preference": o.fulfilment_preference,
         "created_at": iso(o.created_at), "is_demo": o.is_demo,
         "suborders": [suborder_out(s, viewer) for s in subs]}
    if viewer.id == o.consumer_id or viewer.role.value == "admin":
        d.update(delivery_address=o.delivery_address, delivery_lat=o.delivery_lat, delivery_lng=o.delivery_lng)
    if viewer.role.value == "admin":
        d["consumer"] = {"id": o.consumer.id, "name": o.consumer.name, "phone": o.consumer.phone}
    if events is not None:
        d["events"] = [{"id": e.id, "suborder_id": e.suborder_id, "from": e.from_status, "to": e.to_status,
                        "actor_role": e.actor_role, "note": e.note, "at": iso(e.created_at)} for e in events]
    return d
