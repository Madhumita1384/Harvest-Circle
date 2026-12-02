from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow


class Crop(Base):
    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    name_ta: Mapped[str | None] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(40), default="vegetable")
    default_unit: Mapped[str] = mapped_column(String(10), default="kg")
    agmarknet_name: Mapped[str | None] = mapped_column(String(80))  # commodity name in AGMARKNET
    image: Mapped[str | None] = mapped_column(String(255))

    varieties: Mapped[list[CropVariety]] = relationship(back_populates="crop")


class CropVariety(Base):
    __tablename__ = "crop_varieties"
    __table_args__ = (UniqueConstraint("crop_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))

    crop: Mapped[Crop] = relationship(back_populates="varieties")


class InventoryBatch(Base):
    """A harvested (or harvest-scheduled) batch of produce owned by one farmer.

    A batch is the unit of stock that reservations draw from. When `is_listed` is true the batch is
    also a public direct-purchase listing (Mechanism B). `batch_code` is the traceable batch identifier.
    Invariant (DB-enforced): quantity_reserved + quantity_sold <= quantity_total.
    """
    __tablename__ = "inventory_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_code: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.user_id", ondelete="CASCADE"), index=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"), index=True)
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    quantity_total: Mapped[float] = mapped_column(Float)
    quantity_reserved: Mapped[float] = mapped_column(Float, default=0)
    quantity_sold: Mapped[float] = mapped_column(Float, default=0)
    price_per_unit: Mapped[float] = mapped_column(Float)  # farmer's asking price (₹/unit) — set by farmer only
    harvest_date: Mapped[date] = mapped_column(Date)
    is_harvested: Mapped[bool] = mapped_column(Boolean, default=True)
    is_listed: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime, index=True)
    fulfilment_mode: Mapped[str] = mapped_column(String(20), default="platform_delivery")  # or farm_pickup
    min_order_qty: Mapped[float] = mapped_column(Float, default=1)
    description: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active/paused/sold_out/expired
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    farmer = relationship("FarmerProfile")
    crop: Mapped[Crop] = relationship()
    variety: Mapped[CropVariety | None] = relationship()

    __table_args__ = (
        CheckConstraint("quantity_total >= 0", name="ck_batch_total_nonneg"),
        CheckConstraint("quantity_reserved >= 0", name="ck_batch_reserved_nonneg"),
        CheckConstraint("quantity_sold >= 0", name="ck_batch_sold_nonneg"),
        CheckConstraint("quantity_reserved + quantity_sold <= quantity_total + 0.0001", name="ck_batch_no_oversell"),
        CheckConstraint("price_per_unit > 0", name="ck_batch_price_pos"),
        Index("ix_batch_crop_status", "crop_id", "status"),
    )

    @property
    def quantity_available(self) -> float:
        return round(self.quantity_total - self.quantity_reserved - self.quantity_sold, 3)


class InventoryReservation(Base):
    """Stock held against a seller sub-order. held -> committed (on pickup) or released (cancel/expiry)."""
    __tablename__ = "inventory_reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), index=True)
    suborder_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id"), index=True)
    quantity: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), default="held", index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)

    batch: Mapped[InventoryBatch] = relationship()

    __table_args__ = (CheckConstraint("quantity > 0", name="ck_reservation_qty_pos"),)
