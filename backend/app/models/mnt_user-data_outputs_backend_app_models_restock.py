"""Shop restock order models - owned by Md Moniruzzaman.

MVC role: Model. Keeps 100% compatibility with existing columns and statuses
(PENDING, APPROVED, ORDERED, RECEIVED, CANCELLED) while adding location links,
partial approval/dispatch/receive quantities, audit timestamps, and optional
shipment linkage.
"""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, or_, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location
from app.models.product import Product
from app.models.shipment import Shipment

RESTOCK_STATUSES = (
    "PENDING",
    "APPROVED",
    "ORDERED",
    "DISPATCHED",
    "PARTIALLY_RECEIVED",
    "RECEIVED",
    "CANCELLED",
)

OPEN_RESTOCK_STATUSES = (
    "PENDING",
    "APPROVED",
    "ORDERED",
    "DISPATCHED",
    "PARTIALLY_RECEIVED",
)

COMMITTED_RESTOCK_STATUSES = (
    "APPROVED",
    "ORDERED",
    "DISPATCHED",
    "PARTIALLY_RECEIVED",
)


class RestockOrder(Base, Model, TimestampMixin):
    __tablename__ = "restock_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    shop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    requested_by: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Location & fulfilment extensions (nullable so legacy rows stay valid)
    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    shipment_id: Mapped[int | None] = mapped_column(
        ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    approved_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dispatched_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    received_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    location: Mapped[Location | None] = relationship(
        foreign_keys=[location_id], lazy="joined"
    )
    source_location: Mapped[Location | None] = relationship(
        foreign_keys=[source_location_id], lazy="joined"
    )
    shipment: Mapped[Shipment | None] = relationship(
        foreign_keys=[shipment_id], lazy="joined"
    )

    items: Mapped[list["RestockItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def location_name(self) -> str | None:
        return self.location.name if self.location else None

    @property
    def source_location_name(self) -> str | None:
        return self.source_location.name if self.source_location else None

    @property
    def shipment_number(self) -> str | None:
        return self.shipment.shipment_number if self.shipment else None

    @property
    def shipment_status(self) -> str | None:
        return self.shipment.status if self.shipment else None

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @property
    def total_approved_quantity(self) -> int:
        return sum(
            item.approved_quantity if item.approved_quantity is not None else item.quantity
            for item in self.items
        )

    @property
    def total_dispatched_quantity(self) -> int:
        return sum(item.dispatched_quantity for item in self.items)

    @property
    def total_received_quantity(self) -> int:
        return sum(item.received_quantity for item in self.items)

    @classmethod
    def all(
        cls,
        db: Session,
        *,
        status_filter: str | None = None,
        location_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list["RestockOrder"]:
        """SELECT the newest orders first, filtered by status, location and search text."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(cls.order_number.like(pattern), cls.shop_name.like(pattern))
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def open_orders(
        cls, db: Session, *, location_id: int | None = None
    ) -> list["RestockOrder"]:
        """SELECT orders with remaining incoming units (for demand forecasting)."""
        statement = select(cls).where(cls.status.in_(OPEN_RESTOCK_STATUSES))
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        return list(db.scalars(statement).unique().all())

    @classmethod
    def find_item(cls, db: Session, order_id: int, item_id: int) -> "RestockItem | None":
        """SELECT one line that belongs to this order."""
        return db.scalar(
            select(RestockItem).where(
                RestockItem.id == item_id, RestockItem.order_id == order_id
            )
        )


class RestockItem(Base):
    __tablename__ = "restock_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("restock_orders.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dispatched_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    received_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    order: Mapped[RestockOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @property
    def unit_symbol(self) -> str | None:
        if not self.product:
            return None
        sym = getattr(self.product, 'unit_symbol', None)
        if sym:
            return sym
        unit = getattr(self.product, 'unit', None)
        return getattr(unit, 'symbol', None) if unit else None

    @property
    def approved_target(self) -> int:
        """Quantity expected after approval (defaults to requested quantity if unreviewed)."""
        return self.approved_quantity if self.approved_quantity is not None else self.quantity

    @property
    def remaining_to_dispatch(self) -> int:
        return max(0, self.approved_target - self.dispatched_quantity)

    @property
    def dispatch_basis(self) -> int:
        return self.dispatched_quantity if self.dispatched_quantity > 0 else self.approved_target

    @property
    def remaining_to_receive(self) -> int:
        """Units the destination may still confirm.

        Warehouse-sourced orders can only receive what has actually been dispatched.
        Supplier orders (no source warehouse) have no dispatch step, so the approved
        quantity is what is expected.
        """
        order = self.order
        if order is not None and order.source_location_id is not None:
            return max(0, self.dispatched_quantity - self.received_quantity)
        return max(0, self.approved_target - self.received_quantity)

    @property
    def outstanding_quantity(self) -> int:
        """Units still expected from this line across dispatch/receive."""
        return max(0, self.approved_target - self.received_quantity)
