from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow

# Seller sub-order lifecycle. Request-level statuses (requested / offers_received / offer_selected)
# live on DemandRequest; once an offer is selected a sub-order starts at farmer_confirmation_pending.
SUBORDER_STATUSES = [
    "farmer_confirmation_pending", "confirmed", "agent_assigned", "collected", "out_for_delivery",
    "delivered", "cancelled", "farmer_declined", "disputed",
]


class Order(Base):
    """Consumer-facing order. Contains one SellerOrder per farmer, so partial fulfilment by multiple
    farmers never mixes their stock, money or history."""
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    consumer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    source: Mapped[str] = mapped_column(String(12))  # request / listing / group
    request_id: Mapped[int | None] = mapped_column(ForeignKey("demand_requests.id"), index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("group_purchases.id"), index=True)
    delivery_address: Mapped[str] = mapped_column(Text)
    delivery_lat: Mapped[float] = mapped_column(Float)
    delivery_lng: Mapped[float] = mapped_column(Float)
    delivery_date: Mapped[date | None] = mapped_column(Date)
    window_start: Mapped[time | None] = mapped_column(Time)
    window_end: Mapped[time | None] = mapped_column(Time)
    fulfilment_preference: Mapped[str] = mapped_column(String(20), default="delivery")
    status: Mapped[str] = mapped_column(String(28), default="farmer_confirmation_pending", index=True)
    payment_method: Mapped[str] = mapped_column(String(20), default="simulated")  # simulated / cod
    payment_status: Mapped[str] = mapped_column(String(24), default="pending")  # pending/authorized/paid/refunded/partially_refunded
    goods_total: Mapped[float] = mapped_column(Float, default=0)
    delivery_fee: Mapped[float] = mapped_column(Float, default=0)
    platform_fee: Mapped[float] = mapped_column(Float, default=0)
    refund_amount: Mapped[float] = mapped_column(Float, default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(64))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    consumer = relationship("User")
    suborders: Mapped[list[SellerOrder]] = relationship(back_populates="order", order_by="SellerOrder.id")

    __table_args__ = (UniqueConstraint("consumer_id", "idempotency_key", name="uq_order_idempotency"),)

    @property
    def total(self) -> float:
        return round(self.goods_total + self.delivery_fee + self.platform_fee, 2)


class SellerOrder(Base):
    __tablename__ = "seller_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.user_id"), index=True)
    offer_id: Mapped[int | None] = mapped_column(ForeignKey("offers.id"), unique=True)
    status: Mapped[str] = mapped_column(String(28), default="farmer_confirmation_pending", index=True)
    goods_total: Mapped[float] = mapped_column(Float, default=0)
    delivery_fee: Mapped[float] = mapped_column(Float, default=0)
    distance_km: Mapped[float | None] = mapped_column(Float)
    pickup_qr_token: Mapped[str] = mapped_column(String(64), unique=True)
    delivery_otp: Mapped[str] = mapped_column(String(6))  # shown only to the consumer
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0)
    late_alert_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    confirm_deadline: Mapped[datetime | None] = mapped_column(DateTime)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)

    order: Mapped[Order] = relationship(back_populates="suborders")
    farmer = relationship("FarmerProfile")
    offer = relationship("Offer")
    items: Mapped[list[OrderItem]] = relationship(back_populates="suborder")
    reservations = relationship("InventoryReservation")
    assignment: Mapped[DeliveryAssignment | None] = relationship(back_populates="suborder", uselist=False)


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    suborder_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id", ondelete="CASCADE"), index=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_batches.id"))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    variety_id: Mapped[int | None] = mapped_column(ForeignKey("crop_varieties.id"))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(10))
    price_per_unit: Mapped[float] = mapped_column(Float)

    suborder: Mapped[SellerOrder] = relationship(back_populates="items")
    crop = relationship("Crop")
    variety = relationship("CropVariety")
    batch = relationship("InventoryBatch")

    __table_args__ = (CheckConstraint("quantity > 0", name="ck_item_qty_pos"),)

    @property
    def line_total(self) -> float:
        return round(self.quantity * self.price_per_unit, 2)


class OrderStatusEvent(Base):
    """Append-only audit trail of every status change."""
    __tablename__ = "order_status_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    suborder_id: Mapped[int | None] = mapped_column(ForeignKey("seller_orders.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(28))
    to_status: Mapped[str] = mapped_column(String(28))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    actor_role: Mapped[str | None] = mapped_column(String(12))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DeliveryAssignment(Base):
    """open -> accepted -> picked_up -> in_transit -> delivered | cancelled | failed"""
    __tablename__ = "delivery_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    suborder_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id", ondelete="CASCADE"), unique=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)
    pickup_lat: Mapped[float] = mapped_column(Float)
    pickup_lng: Mapped[float] = mapped_column(Float)
    drop_lat: Mapped[float] = mapped_column(Float)
    drop_lng: Mapped[float] = mapped_column(Float)
    distance_km: Mapped[float] = mapped_column(Float)
    agent_fee: Mapped[float] = mapped_column(Float)
    assigned_by_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    tracking_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime)
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_lat: Mapped[float | None] = mapped_column(Float)
    last_lng: Mapped[float | None] = mapped_column(Float)
    last_location_at: Mapped[datetime | None] = mapped_column(DateTime)

    suborder: Mapped[SellerOrder] = relationship(back_populates="assignment")
    agent = relationship("User")


class AssignmentRejection(Base):
    __tablename__ = "assignment_rejections"
    __table_args__ = (UniqueConstraint("assignment_id", "agent_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("delivery_assignments.id", ondelete="CASCADE"))
    agent_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AgentLocation(Base):
    """Location pings — accepted only while an assignment is active (no off-duty tracking)."""
    __tablename__ = "agent_locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("delivery_assignments.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
