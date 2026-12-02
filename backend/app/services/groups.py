from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import FarmerProfile, GroupPurchase, User
from .geo import haversine_km
from .notifications import notify


def close_joining(db: Session, g: GroupPurchase) -> None:
    active = [p for p in g.participants if p.status == "joined"]
    total = sum(p.quantity for p in active)
    if len(active) >= g.min_participants and total >= g.min_total_quantity:
        g.status = "offers_open"
        for f in db.scalars(select(FarmerProfile).join(User, User.id == FarmerProfile.user_id)
                            .where(User.is_active.is_(True))):
            if haversine_km(f.lat, f.lng, g.lat, g.lng) <= g.farmer_radius_km:
                notify(db, f.user_id, "group_demand", f"Group demand: {total:g} {g.unit} {g.crop.name}",
                       f"{len(active)} households in {g.neighbourhood} need it on {g.fulfilment_date:%d %b}.",
                       f"/farmer/groups/{g.id}", external=True)
        msg = f"Joining closed with {len(active)} households and {total:g} {g.unit}. Farmers can now make offers."
    else:
        g.status = "failed"
        msg = (f"Minimums not met ({len(active)}/{g.min_participants} households, {total:g}/"
               f"{g.min_total_quantity:g} {g.unit}). Nobody has been charged.")
    for p in active:
        notify(db, p.consumer_id, "group_update", f"Group '{g.title}' update", msg, f"/consumer/groups/{g.id}")
