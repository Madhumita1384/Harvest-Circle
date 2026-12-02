"""Atomic inventory reservation.

Overselling is prevented by a single conditional UPDATE:

    UPDATE inventory_batches SET quantity_reserved = quantity_reserved + :q
    WHERE id = :id AND status = 'active' AND quantity_total - quantity_reserved - quantity_sold >= :q

The database evaluates the availability check and the increment as one atomic statement, so two
concurrent buyers can never both reserve the same stock (SQLite serialises writers; PostgreSQL takes
a row lock for the UPDATE). A DB CHECK constraint (`ck_batch_no_oversell`) is the final safety net.
"""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..database import utcnow
from ..models import InventoryBatch, InventoryReservation

EPS = 1e-6


class InsufficientStock(HTTPException):
    def __init__(self, available: float | None = None):
        msg = "Not enough stock available for this reservation"
        if available is not None:
            msg += f" (currently available: {available:g})"
        super().__init__(409, msg)


def reserve(db: Session, batch_id: int, quantity: float, suborder_id: int,
            expires_at: datetime | None = None) -> InventoryReservation:
    if quantity <= 0:
        raise HTTPException(422, "Quantity must be positive")
    now = utcnow()
    res = db.execute(
        update(InventoryBatch)
        .where(InventoryBatch.id == batch_id,
               InventoryBatch.status == "active",
               InventoryBatch.valid_until >= now,
               InventoryBatch.quantity_total - InventoryBatch.quantity_reserved - InventoryBatch.quantity_sold
               >= quantity - EPS)
        .values(quantity_reserved=InventoryBatch.quantity_reserved + quantity, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if res.rowcount != 1:
        batch = db.get(InventoryBatch, batch_id)
        if batch is not None:
            db.refresh(batch)
        raise InsufficientStock(batch.quantity_available if batch else None)
    r = InventoryReservation(batch_id=batch_id, suborder_id=suborder_id, quantity=quantity,
                             status="held", expires_at=expires_at)
    db.add(r)
    db.flush()
    _refresh_sold_out(db, batch_id)
    return r


def release(db: Session, reservation: InventoryReservation) -> None:
    if reservation.status != "held":
        return
    db.execute(update(InventoryBatch).where(InventoryBatch.id == reservation.batch_id)
               .values(quantity_reserved=InventoryBatch.quantity_reserved - reservation.quantity, updated_at=utcnow())
               .execution_options(synchronize_session=False))
    reservation.status = "released"
    reservation.resolved_at = utcnow()
    batch = db.get(InventoryBatch, reservation.batch_id)
    db.refresh(batch)
    if batch.status == "sold_out" and batch.quantity_available > EPS and batch.valid_until >= utcnow():
        batch.status = "active"


def commit(db: Session, reservation: InventoryReservation) -> None:
    """Reserved -> sold (called when the agent confirms collection)."""
    if reservation.status != "held":
        return
    db.execute(update(InventoryBatch).where(InventoryBatch.id == reservation.batch_id)
               .values(quantity_reserved=InventoryBatch.quantity_reserved - reservation.quantity,
                       quantity_sold=InventoryBatch.quantity_sold + reservation.quantity, updated_at=utcnow())
               .execution_options(synchronize_session=False))
    reservation.status = "committed"
    reservation.resolved_at = utcnow()
    db.refresh(db.get(InventoryBatch, reservation.batch_id))


def _refresh_sold_out(db: Session, batch_id: int) -> None:
    batch = db.get(InventoryBatch, batch_id)
    db.refresh(batch)
    if batch.quantity_available <= EPS:
        batch.status = "sold_out"
