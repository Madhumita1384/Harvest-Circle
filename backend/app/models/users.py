from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow


class Role(str, enum.Enum):
    farmer = "farmer"
    consumer = "consumer"
    agent = "agent"
    admin = "admin"


class LocationSource(str, enum.Enum):
    gps = "gps"            # captured from device GPS (user consented)
    manual = "manual"      # user-declared on map / typed coordinates
    geocoded = "geocoded"  # derived from typed address via geocoder


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False)  # suspicious-account marker
    flag_reason: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    farmer: Mapped[FarmerProfile | None] = relationship(back_populates="user", uselist=False)
    agent: Mapped[AgentProfile | None] = relationship(back_populates="user", uselist=False,
                                                      foreign_keys="AgentProfile.user_id")
    addresses: Mapped[list[ConsumerAddress]] = relationship(back_populates="user")


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    farm_name: Mapped[str | None] = mapped_column(String(150))
    farm_address: Mapped[str] = mapped_column(Text)
    village: Mapped[str] = mapped_column(String(120))
    district: Mapped[str] = mapped_column(String(120), index=True)
    state: Mapped[str] = mapped_column(String(120))
    pincode: Mapped[str | None] = mapped_column(String(10))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location_source: Mapped[LocationSource] = mapped_column(Enum(LocationSource, native_enum=False))
    land_size_acres: Mapped[float | None] = mapped_column(Float)
    service_radius_km: Mapped[float] = mapped_column(Float, default=25.0)
    bio: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="farmer")
    crops: Mapped[list[FarmerCrop]] = relationship(back_populates="farmer", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_farmer_latlng", "lat", "lng"),)

    @property
    def is_small_marginal(self) -> bool:
        # Govt. of India classification: marginal < 1 ha (2.47 ac), small 1–2 ha (≤ 4.94 ac)
        return self.land_size_acres is not None and self.land_size_acres <= 4.94


class FarmerCrop(Base):
    """Crops a farmer declares they grow and when they expect to have them (declared availability)."""
    __tablename__ = "farmer_crops"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.user_id", ondelete="CASCADE"), index=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    available_from: Mapped[date | None] = mapped_column(Date)
    available_until: Mapped[date | None] = mapped_column(Date)
    weekly_capacity: Mapped[float | None] = mapped_column(Float)  # in crop default unit
    lead_time_hours: Mapped[int] = mapped_column(Integer, default=12)

    farmer: Mapped[FarmerProfile] = relationship(back_populates="crops")
    crop = relationship("Crop")
    variety = relationship("CropVariety")


class ConsumerAddress(Base):
    __tablename__ = "consumer_addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(50), default="Home")
    address_line: Mapped[str] = mapped_column(Text)
    neighbourhood: Mapped[str | None] = mapped_column(String(120), index=True)
    city: Mapped[str | None] = mapped_column(String(120))
    pincode: Mapped[str | None] = mapped_column(String(10))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location_source: Mapped[LocationSource] = mapped_column(Enum(LocationSource, native_enum=False))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship(back_populates="addresses")


class AgentProfile(Base):
    __tablename__ = "agent_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    vehicle_type: Mapped[str] = mapped_column(String(40))
    vehicle_reg_no: Mapped[str] = mapped_column(String(30), unique=True)
    operating_area: Mapped[str] = mapped_column(String(150))
    base_lat: Mapped[float | None] = mapped_column(Float)
    base_lng: Mapped[float | None] = mapped_column(Float)
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, native_enum=False), default=ApprovalStatus.pending, index=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_available: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="agent", foreign_keys=[user_id])
