"""Pydantic request/response schemas (validation + OpenAPI documentation)."""
import re
from datetime import date, datetime, time, timezone
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator, model_validator

T = TypeVar("T")


def _naive_utc(v: datetime) -> datetime:
    # Stored datetimes are naive UTC; convert offset-aware input (e.g. JS toISOString() "...Z") to match
    return v.astimezone(timezone.utc).replace(tzinfo=None) if v.tzinfo is not None else v


UTCDateTime = Annotated[datetime, AfterValidator(_naive_utc)]
PHONE = r"^[6-9]\d{9}$"  # Indian mobile number (10 digits)
LocSource = Literal["gps", "manual", "geocoded"]
Unit = Literal["kg", "quintal", "dozen", "piece", "bunch", "litre"]


def normalize_phone(value: str) -> str:
    """Accept '+91 98765 43210', '098765-43210', '98765 43210' … and return '9876543210'."""
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


class GeoPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    location_source: LocSource = "manual"


# ---------- auth ----------
class _RegisterBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(description="Indian mobile number; +91, spaces, dashes and a leading 0 are accepted")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Literal["en", "ta"] = "en"

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, v: str) -> str:
        p = normalize_phone(v)
        if not re.fullmatch(PHONE, p):
            raise ValueError("Enter a valid 10-digit Indian mobile number (starting with 6, 7, 8 or 9)")
        return p

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        if v.isdigit() or v.isalpha():
            raise ValueError("Password must contain both letters and numbers")
        return v


class FarmerRegister(_RegisterBase, GeoPoint):
    farm_name: str | None = Field(None, max_length=150)
    farm_address: str = Field(min_length=3)
    village: str = Field(min_length=2)
    district: str = Field(min_length=2)
    state: str = Field(min_length=2)
    pincode: str | None = Field(None, pattern=r"^\d{6}$")
    land_size_acres: float | None = Field(None, ge=0, le=10000)


class AddressIn(GeoPoint):
    label: str = Field("Home", max_length=50)
    address_line: str = Field(min_length=3)
    neighbourhood: str | None = None
    city: str | None = None
    pincode: str | None = Field(None, pattern=r"^\d{6}$")
    is_default: bool = True


class ConsumerRegister(_RegisterBase):
    address: AddressIn | None = None


class AgentRegister(_RegisterBase):
    vehicle_type: Literal["bicycle", "two_wheeler", "three_wheeler", "mini_truck", "other"]
    vehicle_reg_no: str = Field(min_length=4, max_length=30)
    operating_area: str = Field(min_length=2, max_length=150)
    base_lat: float | None = Field(None, ge=-90, le=90)
    base_lng: float | None = Field(None, ge=-180, le=180)


class LoginIn(BaseModel):
    identifier: str = Field(description="Email or mobile number")
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


# ---------- profile ----------
class ProfileUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    preferred_language: Literal["en", "ta"] | None = None


class FarmerUpdate(BaseModel):
    farm_name: str | None = None
    farm_address: str | None = None
    village: str | None = None
    district: str | None = None
    state: str | None = None
    pincode: str | None = Field(None, pattern=r"^\d{6}$")
    land_size_acres: float | None = Field(None, ge=0)
    service_radius_km: float | None = Field(None, gt=0, le=100)
    bio: str | None = Field(None, max_length=1000)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    location_source: LocSource | None = None


class FarmerCropIn(BaseModel):
    crop_id: int
    variety_id: int | None = None
    available_from: date | None = None
    available_until: date | None = None
    weekly_capacity: float | None = Field(None, gt=0)
    lead_time_hours: int = Field(12, ge=0, le=240)


class AgentUpdate(BaseModel):
    vehicle_type: str | None = None
    operating_area: str | None = None
    base_lat: float | None = Field(None, ge=-90, le=90)
    base_lng: float | None = Field(None, ge=-180, le=180)
    is_available: bool | None = None


# ---------- inventory / listings ----------
class BatchIn(BaseModel):
    crop_id: int
    variety_id: int | None = None
    unit: Unit = "kg"
    quantity_total: float = Field(gt=0, le=100000)
    price_per_unit: float = Field(gt=0, le=100000)
    harvest_date: date
    is_harvested: bool = True
    is_listed: bool = True
    valid_until: UTCDateTime
    fulfilment_mode: Literal["platform_delivery", "farm_pickup", "both"] = "platform_delivery"
    min_order_qty: float = Field(1, gt=0)
    description: str | None = Field(None, max_length=1000)
    photo_url: str | None = None

    @model_validator(mode="after")
    def min_not_above_total(self):
        if self.min_order_qty > self.quantity_total:
            raise ValueError("Smallest order cannot be more than the quantity you have")
        return self


class BatchUpdate(BaseModel):
    quantity_total: float | None = Field(None, gt=0)
    price_per_unit: float | None = Field(None, gt=0)
    min_order_qty: float | None = Field(None, gt=0)
    valid_until: UTCDateTime | None = None
    is_listed: bool | None = None
    status: Literal["active", "paused"] | None = None
    description: str | None = None
    photo_url: str | None = None


class DeliveryTarget(BaseModel):
    address_id: int | None = None
    address_line: str | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def need_location(self):
        if self.address_id is None and (self.lat is None or self.lng is None or not self.address_line):
            raise ValueError("Provide a saved address_id or address_line with lat/lng")
        return self


class ListingOrderIn(DeliveryTarget):
    quantity: float = Field(gt=0)
    fulfilment: Literal["delivery", "self_pickup"] = "delivery"
    delivery_date: date | None = None
    window_start: time | None = None
    window_end: time | None = None
    idempotency_key: str | None = Field(None, max_length=64)


# ---------- demand requests ----------
class RequestIn(DeliveryTarget):
    crop_id: int
    variety_id: int | None = None
    quantity: float = Field(gt=0, le=10000)
    unit: Unit = "kg"
    budget_per_unit: float | None = Field(None, gt=0)
    required_date: date
    window_start: time | None = None
    window_end: time | None = None
    fulfilment_preference: Literal["delivery", "self_pickup"] = "delivery"
    allow_partial: bool = True
    search_radius_km: float = Field(25, gt=0, le=100)
    notes: str | None = Field(None, max_length=500)
    notify_when_available: bool = True
    neighbourhood: str | None = None


class RequestExpand(BaseModel):
    search_radius_km: float | None = Field(None, gt=0, le=100)
    required_date: date | None = None
    window_start: time | None = None
    window_end: time | None = None
    notify_when_available: bool | None = None


class Selection(BaseModel):
    offer_id: int
    quantity: float = Field(gt=0)


class SelectOffersIn(BaseModel):
    selections: list[Selection] = Field(min_length=1)
    idempotency_key: str | None = Field(None, max_length=64)


# ---------- offers ----------
class OfferIn(BaseModel):
    request_id: int | None = None
    group_id: int | None = None
    batch_id: int | None = None
    quantity_offered: float = Field(gt=0)
    price_per_unit: float = Field(gt=0, le=100000)
    harvest_date: date
    estimated_fulfilment_at: UTCDateTime
    expires_at: UTCDateTime | None = None
    note: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def one_target(self):
        if (self.request_id is None) == (self.group_id is None):
            raise ValueError("Provide exactly one of request_id or group_id")
        return self


# ---------- groups ----------
class GroupIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    crop_id: int
    variety_id: int | None = None
    unit: Unit = "kg"
    neighbourhood: str = Field(min_length=2)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    join_radius_km: float = Field(3, gt=0, le=15)
    farmer_radius_km: float = Field(30, gt=0, le=100)
    target_quantity: float | None = Field(None, gt=0)
    min_participants: int = Field(3, ge=2, le=200)
    min_total_quantity: float = Field(10, gt=0)
    join_deadline: UTCDateTime
    offer_deadline: UTCDateTime
    fulfilment_date: date
    window_start: time | None = None
    window_end: time | None = None
    my_quantity: float = Field(gt=0)
    my_max_price: float = Field(gt=0)
    address_line: str = Field(min_length=3)
    my_lat: float | None = None
    my_lng: float | None = None

    @model_validator(mode="after")
    def deadlines(self):
        if self.offer_deadline <= self.join_deadline:
            raise ValueError("Offer deadline must be after the joining deadline")
        if self.fulfilment_date < self.offer_deadline.date():
            raise ValueError("Fulfilment date must be on/after the offer deadline")
        return self


class GroupJoin(BaseModel):
    quantity: float = Field(gt=0, le=500)
    max_price_per_unit: float = Field(gt=0)
    address_line: str = Field(min_length=3)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class GroupAward(BaseModel):
    offer_ids: list[int] = Field(min_length=1)


# ---------- orders / delivery ----------
class ConfirmIn(BaseModel):
    batch_id: int | None = None


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class OptionalReason(BaseModel):
    reason: str | None = Field(None, max_length=500)


class QRIn(BaseModel):
    token: str = Field(min_length=8, max_length=200)


class OTPIn(BaseModel):
    otp: str = Field(pattern=r"^\d{6}$")


class LocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(None, ge=0)


class ManualAssign(BaseModel):
    agent_id: int


# ---------- feedback ----------
class ReviewIn(BaseModel):
    suborder_id: int
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(None, max_length=1000)


class ComplaintIn(BaseModel):
    order_id: int
    suborder_id: int | None = None
    category: Literal["quality", "quantity", "late", "not_delivered", "behaviour", "payment", "other"]
    description: str = Field(min_length=10, max_length=2000)


class ComplaintResolve(BaseModel):
    status: Literal["investigating", "resolved", "rejected"]
    resolution: str = Field(min_length=3)
    refund_amount: float = Field(0, ge=0)
    deactivate_user_id: int | None = None


class FlagIn(BaseModel):
    reason: str = Field(min_length=3)
