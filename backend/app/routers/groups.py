"""Neighbourhood group purchasing (demand aggregation).

Rules: participants join within `join_radius_km` of the group centre before `join_deadline`, each with
their own quantity and maximum acceptable price (their consent). After the join deadline the group needs
`min_participants` and `min_total_quantity`; otherwise it fails and nobody is charged. Farmers may offer
the whole aggregated quantity or a part. The coordinator awards offers; allocation is cheapest-first and
only to participants whose max price >= offer price. Every participant gets a separate order.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import Crop, GroupParticipant, GroupPurchase, Offer, User
from ..schemas import GroupAward, GroupIn, GroupJoin
from ..security import get_current_user, require_consumer, require_farmer
from ..serializers import group_out, offer_out, order_out
from ..services import orders as order_svc
from ..services.codes import short_code
from ..services.geo import haversine_km
from ..services.groups import close_joining
from ..services.notifications import notify
from ..utils import ist_to_utc, today_ist

router = APIRouter(tags=["group purchases"])


@router.get("/groups")
def nearby_groups(lat: float, lng: float, radius_km: float = Query(5, gt=0, le=50), crop_id: int | None = None,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(GroupPurchase).where(GroupPurchase.status.in_(["collecting", "offers_open", "awarded"]))
    if crop_id:
        stmt = stmt.where(GroupPurchase.crop_id == crop_id)
    out = []
    for g in db.scalars(stmt):
        d = haversine_km(g.lat, g.lng, lat, lng)
        if d <= max(radius_km, g.join_radius_km):
            out.append({**group_out(g, user), "distance_km": round(d, 2), "can_join": d <= g.join_radius_km})
    return sorted(out, key=lambda x: x["join_deadline"])


@router.get("/groups/mine")
def my_groups(user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    rows = db.scalars(select(GroupPurchase).join(GroupParticipant)
                      .where(GroupParticipant.consumer_id == user.id).order_by(GroupPurchase.created_at.desc())).all()
    return [group_out(g, user) for g in rows]


@router.post("/groups", status_code=201)
def create_group(data: GroupIn, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    if not db.get(Crop, data.crop_id):
        raise HTTPException(404, "Crop not found")
    now = utcnow()
    if data.join_deadline <= now:
        raise HTTPException(422, "Joining deadline must be in the future")
    if data.fulfilment_date < today_ist():
        raise HTTPException(422, "Fulfilment date cannot be in the past")
    g = GroupPurchase(code=short_code("G", 6), creator_id=user.id, is_demo=user.is_demo,
                      **data.model_dump(exclude={"my_quantity", "my_max_price", "address_line", "my_lat", "my_lng"}))
    db.add(g)
    db.flush()
    db.add(GroupParticipant(group_id=g.id, consumer_id=user.id, quantity=data.my_quantity,
                            max_price_per_unit=data.my_max_price, address_line=data.address_line,
                            lat=data.my_lat if data.my_lat is not None else data.lat,
                            lng=data.my_lng if data.my_lng is not None else data.lng))
    db.commit()
    db.refresh(g)
    return group_out(g, user)


@router.get("/groups/{group_id}")
def group_detail(group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    g = db.get(GroupPurchase, group_id)
    if not g:
        raise HTTPException(404, "Group not found")
    d = group_out(g, user)
    if user.role.value == "farmer":
        mine = next((o for o in g.offers if o.farmer_id == user.id and o.status != "withdrawn"), None)
        d["my_offer"] = offer_out(mine) if mine else None
        d["distance_km"] = round(haversine_km(user.farmer.lat, user.farmer.lng, g.lat, g.lng), 1)
    else:
        d["offers"] = sorted([offer_out(o, g.lat, g.lng) for o in g.offers
                              if o.status in ("submitted", "selected", "confirmed")],
                             key=lambda x: x["price_per_unit"])
    return d


@router.post("/groups/{group_id}/join")
def join_group(group_id: int, data: GroupJoin, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    g = db.get(GroupPurchase, group_id)
    if not g or g.status != "collecting" or g.join_deadline <= utcnow():
        raise HTTPException(409, "This group is no longer accepting members")
    if haversine_km(g.lat, g.lng, data.lat, data.lng) > g.join_radius_km:
        raise HTTPException(422, f"Your address must be within {g.join_radius_km:g} km of {g.neighbourhood}")
    p = db.scalar(select(GroupParticipant).where(GroupParticipant.group_id == g.id,
                                                 GroupParticipant.consumer_id == user.id))
    if p:
        p.quantity, p.max_price_per_unit, p.status = data.quantity, data.max_price_per_unit, "joined"
        p.address_line, p.lat, p.lng = data.address_line, data.lat, data.lng
    else:
        db.add(GroupParticipant(group_id=g.id, consumer_id=user.id, **data.model_dump()))
    db.commit()
    db.refresh(g)
    return group_out(g, user)


@router.post("/groups/{group_id}/leave")
def leave_group(group_id: int, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    g = db.get(GroupPurchase, group_id)
    p = g and db.scalar(select(GroupParticipant).where(GroupParticipant.group_id == g.id,
                                                       GroupParticipant.consumer_id == user.id))
    if not p:
        raise HTTPException(404, "You are not in this group")
    if g.status not in ("collecting", "offers_open"):
        raise HTTPException(409, "Allocations are done; cancel your order instead")
    p.status = "withdrawn"
    db.commit()
    return group_out(g, user)


@router.post("/groups/{group_id}/close-joining")
def close_now(group_id: int, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    """Coordinator may close joining early (useful in demos); same minimum rules apply."""
    g = db.get(GroupPurchase, group_id)
    if not g or g.creator_id != user.id:
        raise HTTPException(403, "Only the group coordinator can do this")
    if g.status != "collecting":
        raise HTTPException(409, f"Group is {g.status}")
    close_joining(db, g)
    db.commit()
    return group_out(g, user)


@router.post("/groups/{group_id}/award", status_code=201)
def award_group(group_id: int, data: GroupAward, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    g = db.get(GroupPurchase, group_id)
    if not g or g.creator_id != user.id:
        raise HTTPException(403, "Only the group coordinator can award offers")
    if g.status != "offers_open":
        raise HTTPException(409, "Offers can be awarded after joining closes with minimums met")
    now = utcnow()
    offers = []
    for oid in data.offer_ids:
        o = db.get(Offer, oid)
        if not o or o.group_id != g.id or o.status != "submitted" or o.expires_at <= now:
            raise HTTPException(409, f"Offer {oid} is not available")
        offers.append(o)
    offers.sort(key=lambda o: o.price_per_unit)
    participants = [p for p in g.participants if p.status == "joined"]
    capacity = {o.id: o.quantity_offered for o in offers}
    allocation: dict[int, list[tuple[Offer, float]]] = {}
    for p in sorted(participants, key=lambda p: p.joined_at):
        need = p.quantity
        for o in offers:
            if need <= 0:
                break
            if o.price_per_unit > p.max_price_per_unit + 1e-9 or capacity[o.id] <= 0:
                continue
            q = min(need, capacity[o.id])
            capacity[o.id] -= q
            need -= q
            allocation.setdefault(p.id, []).append((o, q))
    if not allocation:
        raise HTTPException(422, "No participant's maximum price covers these offers")
    for o in offers:
        o.quantity_selected = round(o.quantity_offered - capacity[o.id], 3)
        o.status = "selected" if o.quantity_selected > 0 else "rejected"
    created = []
    for p in participants:
        lines = allocation.get(p.id)
        if not lines:
            p.status = "unallocated"
            notify(db, p.consumer_id, "group_unallocated", f"No allocation in '{g.title}'",
                   "No awarded offer was within your maximum price, so you have not been charged.",
                   f"/consumer/groups/{g.id}")
            continue
        p.status = "allocated"
        p.quantity_allocated = sum(q for _, q in lines)
        consumer = db.get(User, p.consumer_id)
        order = order_svc.create_order(
            db, consumer, "group",
            [order_svc.Line(farmer_id=o.farmer_id, crop_id=o.crop_id, variety_id=o.variety_id, quantity=q,
                            unit=o.unit, price_per_unit=o.price_per_unit, offer_id=None, batch_id=o.batch_id)
             for o, q in lines],
            p.address_line, p.lat, p.lng, g.fulfilment_date, g.window_start, g.window_end, group_id=g.id)
        created.append(order.id)
        notify(db, p.consumer_id, "group_allocated", f"Group '{g.title}': {p.quantity_allocated:g} {g.unit} allocated",
               "Each farmer will now confirm and reserve stock for your separate order.",
               f"/consumer/orders/{order.id}")
    g.status = "awarded"
    db.commit()
    return {"group": group_out(g, user), "orders_created": created}


@router.get("/farmer/groups")
def farmer_groups(user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    f = user.farmer
    out = []
    for g in db.scalars(select(GroupPurchase).where(GroupPurchase.status.in_(["collecting", "offers_open"]),
                                                    GroupPurchase.offer_deadline > utcnow())):
        d = haversine_km(f.lat, f.lng, g.lat, g.lng)
        if d <= g.farmer_radius_km:
            mine = next((o for o in g.offers if o.farmer_id == user.id and o.status != "withdrawn"), None)
            out.append({**group_out(g), "distance_km": round(d, 1), "my_offer": offer_out(mine) if mine else None})
    return out
