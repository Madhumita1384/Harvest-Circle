from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import (AgentProfile, ApprovalStatus, ConsumerAddress, FarmerProfile, LocationSource, Role, User)
from ..schemas import AgentRegister, ConsumerRegister, FarmerRegister, LoginIn, TokenOut, normalize_phone
from ..security import create_access_token, get_current_user, hash_password, verify_password
from ..serializers import user_out
from ..services.notifications import notify
from ..utils import RateLimiter, client_ip

router = APIRouter(prefix="/auth", tags=["auth"])
login_limiter = RateLimiter(limit=10, window_s=60)
register_limiter = RateLimiter(limit=20, window_s=3600)


def _ensure_unique(db: Session, phone: str, email: str) -> None:
    if db.scalar(select(User).where(or_(User.phone == phone, User.email == email.lower()))):
        raise HTTPException(409, "An account with this phone number or email already exists")


def _base_user(data, role: Role) -> User:
    return User(role=role, name=data.name.strip(), phone=data.phone, email=data.email.lower(),
                password_hash=hash_password(data.password), preferred_language=data.preferred_language)


def _token(user: User) -> dict:
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user_out(user)}


@router.post("/register/farmer", response_model=TokenOut, status_code=201)
def register_farmer(data: FarmerRegister, request: Request, db: Session = Depends(get_db)):
    register_limiter.check(client_ip(request))
    _ensure_unique(db, data.phone, data.email)
    user = _base_user(data, Role.farmer)
    db.add(user)
    db.flush()
    db.add(FarmerProfile(user_id=user.id, farm_name=data.farm_name, farm_address=data.farm_address,
                         village=data.village, district=data.district, state=data.state, pincode=data.pincode,
                         lat=data.lat, lng=data.lng, location_source=LocationSource(data.location_source),
                         land_size_acres=data.land_size_acres))
    db.commit()
    db.refresh(user)
    return _token(user)


@router.post("/register/consumer", response_model=TokenOut, status_code=201)
def register_consumer(data: ConsumerRegister, request: Request, db: Session = Depends(get_db)):
    register_limiter.check(client_ip(request))
    _ensure_unique(db, data.phone, data.email)
    user = _base_user(data, Role.consumer)
    db.add(user)
    db.flush()
    if data.address:
        a = data.address
        db.add(ConsumerAddress(user_id=user.id, label=a.label, address_line=a.address_line,
                               neighbourhood=a.neighbourhood, city=a.city, pincode=a.pincode, lat=a.lat, lng=a.lng,
                               location_source=LocationSource(a.location_source), is_default=True))
    db.commit()
    db.refresh(user)
    return _token(user)


@router.post("/register/agent", response_model=TokenOut, status_code=201)
def register_agent(data: AgentRegister, request: Request, db: Session = Depends(get_db)):
    register_limiter.check(client_ip(request))
    _ensure_unique(db, data.phone, data.email)
    reg = data.vehicle_reg_no.upper().replace(" ", "")
    if db.scalar(select(AgentProfile).where(AgentProfile.vehicle_reg_no == reg)):
        raise HTTPException(409, "This vehicle is already registered")
    user = _base_user(data, Role.agent)
    db.add(user)
    db.flush()
    db.add(AgentProfile(user_id=user.id, vehicle_type=data.vehicle_type, vehicle_reg_no=reg,
                        operating_area=data.operating_area, base_lat=data.base_lat, base_lng=data.base_lng,
                        approval_status=ApprovalStatus.pending))
    for admin in db.scalars(select(User).where(User.role == Role.admin, User.is_active.is_(True))):
        notify(db, admin.id, "agent_pending", "Delivery agent awaiting approval",
               f"{user.name} ({data.vehicle_type}, {reg}) registered for {data.operating_area}.", "/admin/agents")
    db.commit()
    db.refresh(user)
    return _token(user)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    ident = data.identifier.strip().lower()
    if "@" not in ident:  # phone number typed in any common format
        ident = normalize_phone(ident)
    login_limiter.check(f"{client_ip(request)}:{ident}")
    user = db.scalar(select(User).where(or_(User.email == ident, User.phone == ident)))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Incorrect email/phone or password")
    if not user.is_active:
        raise HTTPException(403, "This account has been deactivated. Contact support.")
    user.last_login_at = utcnow()
    db.commit()
    return _token(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)
