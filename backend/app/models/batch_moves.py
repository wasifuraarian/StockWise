"""Keeps expiry batches in step with stock movements (MVC: Model).

Batched units leave a location earliest-expiry first (FEFO). Units sent by a transfer or a
restock order are remembered here while on the road, then added to the batches of
whichever location receives them (or gets them back).
"""

from datetime import date

from sqlalchemy import Date, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database.base import Base


class BatchInTransit(Base):
    __tablename__ = "stock_batches_in_transit"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_type: Mapped[str] = mapped_column(String(10), nullable=False)  # TRANSFER | RESTOCK
    item_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    batch_number: Mapped[str] = mapped_column(String(40), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    received_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)


def _batches(db: Session, product_id: int, location_id: int) -> list:
    from app.models.alert import StockBatch

    db.flush()
    return StockBatch.listing(db, product_id=product_id, location_id=location_id)


def trim_batches(db: Session, product_id: int, location_id: int, on_hand: int) -> None:
    """Batches can never hold more than the stock there: drop the excess, earliest expiry first."""
    rows = _batches(db, product_id, location_id)
    excess = sum(row.quantity for row in rows) - max(0, on_hand)
    for row in rows:
        if excess <= 0:
            break
        used = min(row.quantity, excess)
        row.quantity -= used
        excess -= used


def send_batches(db, source_type: str, item_id: int, product, location, quantity: int) -> None:
    """Take units out of the source batches. Call BEFORE the stock itself is reduced."""
    from app.models.location import LocationStock

    trim_batches(db, product.id, location.id, LocationStock.quantity_at(db, product, location))
    for row in _batches(db, product.id, location.id):
        if quantity <= 0:
            break
        taken = min(row.quantity, quantity)
        if taken <= 0:
            continue
        row.quantity -= taken
        quantity -= taken
        db.add(BatchInTransit(
            source_type=source_type, item_id=item_id, batch_number=row.batch_number,
            expiry_date=row.expiry_date, received_on=row.received_on, quantity=taken,
        ))


def deliver_batches(db, source_type: str, item_id: int, product, location, quantity: int) -> None:
    """Add up to `quantity` of the units on the road to the batches of this location."""
    from app.models.alert import StockBatch

    db.flush()
    moving = db.scalars(
        select(BatchInTransit)
        .where(BatchInTransit.source_type == source_type, BatchInTransit.item_id == item_id)
        .order_by(BatchInTransit.expiry_date, BatchInTransit.id)
    ).all()
    for move in moving:
        if quantity <= 0:
            break
        arrived = min(move.quantity, quantity)
        quantity -= arrived
        target = next(
            (b for b in _batches(db, product.id, location.id) if b.batch_number == move.batch_number),
            None,
        )
        if target is None:
            db.add(StockBatch(
                product_id=product.id, location_id=location.id, batch_number=move.batch_number,
                quantity=arrived, expiry_date=move.expiry_date, received_on=move.received_on,
            ))
        else:
            target.quantity += arrived
            target.expiry_date = min(target.expiry_date, move.expiry_date)
        move.quantity -= arrived
        if move.quantity == 0:
            db.delete(move)
