"""Stock transfer models (Cross-location inventory & transfers).

MVC role: Model. A transfer moves units from one location to another in two steps:

* sending takes the units out of the source location straight away; from then on they
  are "in transit" - they belong to no location until the receiver confirms them.
* receiving adds the confirmed units to the destination. Units that never arrive are
  returned to the sender when the transfer is closed short or cancelled.

    IN_TRANSIT -> PARTIALLY_RECEIVED -> RECEIVED        (or IN_TRANSIT -> CANCELLED)
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, or_, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location
from app.models.product import Product

TRANSFER_STATUSES = ("IN_TRANSIT", "PARTIALLY_RECEIVED", "RECEIVED", "CANCELLED")
OPEN_TRANSFER_STATUSES = ("IN_TRANSIT", "PARTIALLY_RECEIVED")


class StockTransfer(Base, Model, TimestampMixin):
    __tablename__ = "stock_transfers"

    id: Mapped[int] = mapped_column(primary_key=True)
    transfer_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    source_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    destination_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="IN_TRANSIT", index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    sent_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    received_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    source_location: Mapped[Location] = relationship(
        foreign_keys=[source_location_id], lazy="joined"
    )
    destination_location: Mapped[Location] = relationship(
        foreign_keys=[destination_location_id], lazy="joined"
    )
    items: Mapped[list["StockTransferItem"]] = relationship(
        back_populates="transfer",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="StockTransferItem.id",
    )

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_TRANSFER_STATUSES

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @property
    def total_received(self) -> int:
        return sum(item.received_quantity for item in self.items)

    @property
    def total_returned(self) -> int:
        return sum(item.returned_quantity for item in self.items)

    @property
    def total_outstanding(self) -> int:
        return sum(item.outstanding_quantity for item in self.items)

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    @classmethod
    def recent(
        cls,
        db: Session,
        *,
        status: str | None = None,
        location_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list["StockTransfer"]:
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if status == "OPEN":
            statement = statement.where(cls.status.in_(OPEN_TRANSFER_STATUSES))
        elif status:
            statement = statement.where(cls.status == status)
        if location_id is not None:
            statement = statement.where(
                or_(
                    cls.source_location_id == location_id,
                    cls.destination_location_id == location_id,
                )
            )
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(cls.transfer_number.like(pattern), cls.sent_by.like(pattern), cls.notes.like(pattern))
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def incoming_units(cls, db: Session) -> dict[tuple[int, int], int]:
        """(product id, destination location id) -> units still on the road."""
        rows = db.execute(
            select(
                StockTransferItem.product_id,
                cls.destination_location_id,
                StockTransferItem.quantity,
                StockTransferItem.received_quantity,
                StockTransferItem.returned_quantity,
            )
            .join(cls, cls.id == StockTransferItem.transfer_id)
            .where(cls.status.in_(OPEN_TRANSFER_STATUSES))
        ).all()
        incoming: dict[tuple[int, int], int] = {}
        for product_id, location_id, sent, received, returned in rows:
            outstanding = max(0, sent - received - returned)
            if outstanding:
                key = (product_id, location_id)
                incoming[key] = incoming.get(key, 0) + outstanding
        return incoming


class StockTransferItem(Base):
    __tablename__ = "stock_transfer_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    transfer_id: Mapped[int] = mapped_column(
        ForeignKey("stock_transfers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    received_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    returned_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    transfer: Mapped[StockTransfer] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def outstanding_quantity(self) -> int:
        """Units sent that are still on the road (not received, not returned)."""
        return max(0, self.quantity - self.received_quantity - self.returned_quantity)

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @property
    def unit_symbol(self) -> str | None:
        return self.product.unit_symbol if self.product else None
