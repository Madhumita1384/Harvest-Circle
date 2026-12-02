from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ConsumerAddress, Crop, FarmerCrop, LocationSource, Role, User
from ..schemas import AddressIn, AgentUpdate, FarmerCropIn, FarmerUpdate, ProfileUpdate
from ..security import get_current_user, require_consumer, require_farmer, require_roles
from ..serializers import address_out, crop_out, user_out

router = APIRouter(tags=["profile"])


@router.patch("/me")
def update_me(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user_out(user)


@router.patch("/me/farmer")
def update_farmer(data: FarmerUpdate, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    f = user.farmer
    vals = data.model_dump(exclude_none=True)
    if ("lat" in vals) != ("lng" in vals):
        raise HTTPException(422, "Provide both lat and lng")
    if "location_source" in vals:
        vals["location_source"] = LocationSource(vals["location_source"])
    for k, v in vals.items():
        setattr(f, k, v)
    db.commit()
    return user_out(user)


@router.patch("/me/agent")
def update_agent(data: AgentUpdate, user: User = Depends(require_roles(Role.agent)), db: Session = Depends(get_db)):
    a = user.agent
    vals = data.model_dump(exclude_none=True)
    if vals.get("is_available") and a.approval_status.value != "approved":
        raise HTTPException(403, "You can go online after an administrator approves your account")
    for k, v in vals.items():
        setattr(a, k, v)
    db.commit()
    return user_out(user)


# ----- consumer addresses -----
@router.get("/me/addresses")
def list_addresses(user: User = Depends(require_consumer)):
    return [address_out(a) for a in user.addresses]


@router.post("/me/addresses", status_code=201)
def add_address(data: AddressIn, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    if data.is_default or not user.addresses:
        db.execute(update(ConsumerAddress).where(ConsumerAddress.user_id == user.id).values(is_default=False))
    a = ConsumerAddress(user_id=user.id, **data.model_dump(exclude={"location_source", "is_default"}),
                        location_source=LocationSource(data.location_source),
                        is_default=data.is_default or not user.addresses)
    db.add(a)
    db.commit()
    return address_out(a)


@router.delete("/me/addresses/{address_id}", status_code=204)
def delete_address(address_id: int, user: User = Depends(require_consumer), db: Session = Depends(get_db)):
    a = db.get(ConsumerAddress, address_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Address not found")
    db.delete(a)
    db.commit()


# ----- farmer declared crops -----
@router.get("/me/crops")
def my_crops(user: User = Depends(require_farmer)):
    return [{"id": c.id, "crop": crop_out(c.crop), "variety": c.variety.name if c.variety else None,
             "available_from": c.available_from, "available_until": c.available_until,
             "weekly_capacity": c.weekly_capacity, "lead_time_hours": c.lead_time_hours} for c in user.farmer.crops]


@router.post("/me/crops", status_code=201)
def add_crop(data: FarmerCropIn, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    if not db.get(Crop, data.crop_id):
        raise HTTPException(404, "Crop not found")
    if data.available_from and data.available_until and data.available_until < data.available_from:
        raise HTTPException(422, "available_until must be after available_from")
    fc = FarmerCrop(farmer_id=user.id, **data.model_dump())
    db.add(fc)
    db.commit()
    return {"id": fc.id}


@router.delete("/me/crops/{fc_id}", status_code=204)
def delete_crop(fc_id: int, user: User = Depends(require_farmer), db: Session = Depends(get_db)):
    fc = db.get(FarmerCrop, fc_id)
    if not fc or fc.farmer_id != user.id:
        raise HTTPException(404, "Not found")
    db.delete(fc)
    db.commit()


@router.get("/crops", tags=["catalog"])
def list_crops(db: Session = Depends(get_db)):
    return [crop_out(c) for c in db.scalars(select(Crop).order_by(Crop.name))]
