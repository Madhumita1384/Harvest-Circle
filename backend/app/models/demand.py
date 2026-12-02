from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        Time, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow


class DemandRequest(Base):
    """Mechanism A: a consumer's purchasing requirement broadcast to nearby eligible farmers.

    Status: open -> offers_received -> offer_selected -> (partially_)fulfilled | expired | cancelled
    `fulfilled` is only reached when farmer-confirmed sub-orders cover the requested quantity.
    """
    __tablename__ = "demand_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    consumer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    budget_per_unit: Mapped[float | None] = mapped_column(Float)
    required_date: Mapped[date] = mapped_column(Date, index=True)
    window_start: Mapped[time | None] = mapped_column(Time)
    window_end: Mapped[time | None] = mapped_column(Time)
    fulfilment_preference: Mapped[str] = mapped_column(String(20), default="delivery")  # delivery / self_pickup
    allow_partial: Mapped[bool] = mapped_column(Boolean, default=True)
    search_radius_km: Mapped[float] = mapped_column(Float, default=25)
    address_line: Mapped[str] = mapped_column(Text)
    neighbourhood: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    notify_when_available: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    quantity_confirmed: Mapped[float] = mapped_column(Float, default=0)
    eligible_farmer_count: Mapped[int] = mapped_column(Integer, default=0)
    unanswered_alert_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    crop = relationship("Crop")
    variety = relationship("CropVariety")
    consumer = relationship("User")
    offers: Mapped[list[Offer]] = relationship(back_populates="request")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_request_qty_pos"),
        Index("ix_request_latlng", "lat", "lng"),
    )


class GroupPurchase(Base):
    """Neighbourhood demand aggregation. Participants join with their own quantity and the maximum
    price they consent to; offers are allocated only within that consent.

    Status: collecting -> offers_open (join deadline passed & minimums met) -> awarded -> completed
            collecting -> failed (minimums not met) | cancelled
    """
    __tablename__ = "group_purchases"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    neighbourhood: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    join_radius_km: Mapped[float] = mapped_column(Float, default=3)
    farmer_radius_km: Mapped[float] = mapped_column(Float, default=30)
    target_quantity: Mapped[float | None] = mapped_column(Float)
    min_participants: Mapped[int] = mapped_column(Integer, default=3)
    min_total_quantity: Mapped[float] = mapped_column(Float, default=10)
    join_deadline: Mapped[datetime] = mapped_column(DateTime, index=True)
    offer_deadline: Mapped[datetime] = mapped_column(DateTime)
    fulfilment_date: Mapped[date] = mapped_column(Date)
    window_start: Mapped[time | None] = mapped_column(Time)
    window_end: Mapped[time | None] = mapped_column(Time)
    status: Mapped[str] = mapped_column(String(20), default="collecting", index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    crop = relationship("Crop")
    variety = relationship("CropVariety")
    participants: Mapped[list[GroupParticipant]] = relationship(back_populates="group")
    offers: Mapped[list[Offer]] = relationship(back_populates="group")


class GroupParticipant(Base):
    __tablename__ = "group_participants"
    __table_args__ = (UniqueConstraint("group_id", "consumer_id", name="uq_group_consumer"),
                      CheckConstraint("quantity > 0", name="ck_participant_qty_pos"))

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("group_purchases.id", ondelete="CASCADE"), index=True)
    consumer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    quantity: Mapped[float] = mapped_column(Float)
    max_price_per_unit: Mapped[float] = mapped_column(Float)
    address_line: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), default="joined")  # joined/allocated/unallocated/withdrawn
    quantity_allocated: Mapped[float] = mapped_column(Float, default=0)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    group: Mapped[GroupPurchase] = relationship(back_populates="participants")
    consumer = relationship("User")


class Offer(Base):
    """A farmer's response to a demand request or group purchase.

    submitted -> selected (consumer chose it) -> confirmed (farmer confirmed + stock reserved)
              -> declined (farmer could not confirm) | rejected (not chosen) | withdrawn | expired
    """
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.user_id"), index=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("demand_requests.id"), index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("group_purchases.id"), index=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_batches.id"))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    quantity_offered: Mapped[float] = mapped_column(Float)
    quantity_selected: Mapped[float] = mapped_column(Float, default=0)
    price_per_unit: Mapped[float] = mapped_column(Float)
    harvest_date: Mapped[date] = mapped_column(Date)
    estimated_fulfilment_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="submitted", index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    request: Mapped[DemandRequest | None] = relationship(back_populates="offers")
    group: Mapped[GroupPurchase | None] = relationship(back_populates="offers")
    farmer = relationship("FarmerProfile")
    batch = relationship("InventoryBatch")
    crop = relationship("Crop")
    variety = relationship("CropVariety")

    __table_args__ = (
        CheckConstraint("quantity_offered > 0", name="ck_offer_qty_pos"),
        CheckConstraint("price_per_unit > 0", name="ck_offer_price_pos"),
        CheckConstraint("(request_id IS NOT NULL) OR (group_id IS NOT NULL)", name="ck_offer_target"),
    )
