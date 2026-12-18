"""Purchase order models - owned by Tadline Kabir (Feature 12).

MVC role: Model. A purchase order moves through
DRAFT -> SENT -> PARTIALLY_RECEIVED -> RECEIVED (or CANCELLED before any goods
arrive). Every delivery is saved as a receipt so the quantity received in each
delivery is kept.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    or_,
    select,
    text,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.catalog import Supplier
from app.models.location import Location
from app.models.product import Product

PO_STATUSES = ("DRAFT", "SENT", "PARTIALLY_RECEIVED", "RECEIVED", "CANCELLED")
RECEIVABLE_STATUSES = ("SENT", "PARTIALLY_RECEIVED")


class PurchaseOrder(Base, Model, TimestampMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    po_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id"), nullable=False, index=True
    )
    # Where the goods are stored on arrival (NULL = the primary warehouse).
    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    order_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by: Mapped[str] = mapped_column(String(80), nullable=False)
    sent_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    location: Mapped[Location | None] = relationship(lazy="joined")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PurchaseOrderItem.id",
    )
    receipts: Mapped[list["PurchaseOrderReceipt"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PurchaseOrderReceipt.id",
    )

    @property
    def supplier_name(self) -> str:
        return self.supplier.name if self.supplier else ""

    @property
    def location_name(self) -> str | None:
        return self.location.name if self.location else None

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @property
    def received_total(self) -> int:
        return sum(item.received_quantity for item in self.items)

    @property
    def total_amount(self) -> Decimal:
        return sum((item.line_total for item in self.items), Decimal("0"))

    @property
    def is_overdue(self) -> bool:
        return (
            self.status in RECEIVABLE_STATUSES
            and self.expected_date is not None
            and self.expected_date < date.today()
        )

    @classmethod
    def all(
        cls,
        db: Session,
        *,
        status_filter: str | None = None,
        supplier_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list["PurchaseOrder"]:
        """SELECT the newest purchase orders first, with optional filters."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        if supplier_id is not None:
            statement = statement.where(cls.supplier_id == supplier_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    cls.po_number.like(pattern),
                    cls.supplier.has(Supplier.name.like(pattern)),
                )
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def find_item(
        cls, db: Session, order_id: int, item_id: int
    ) -> "PurchaseOrderItem | None":
        """SELECT one line that belongs to this order."""
        return db.scalar(
            select(PurchaseOrderItem).where(
                PurchaseOrderItem.id == item_id,
                PurchaseOrderItem.purchase_order_id == order_id,
            )
        )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "product_id", name="uq_po_item_product"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    received_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    order: Mapped[PurchaseOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @property
    def unit_symbol(self) -> str | None:
        return self.product.unit_symbol if self.product else None

    @property
    def remaining_quantity(self) -> int:
        return max(0, self.quantity - self.received_quantity)

    @property
    def line_total(self) -> Decimal:
        return Decimal(str(self.unit_price or 0)) * self.quantity


class PurchaseOrderReceipt(Base, Model, TimestampMixin):
    """One delivery against a purchase order (a goods received note)."""

    __tablename__ = "purchase_order_receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    received_by: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    order: Mapped[PurchaseOrder] = relationship(back_populates="receipts")
    items: Mapped[list["PurchaseOrderReceiptItem"]] = relationship(
        back_populates="receipt",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PurchaseOrderReceiptItem.id",
    )


class PurchaseOrderReceiptItem(Base):
    __tablename__ = "purchase_order_receipt_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_order_receipts.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_order_items.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    receipt: Mapped[PurchaseOrderReceipt] = relationship(back_populates="items")
    item: Mapped[PurchaseOrderItem] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.item.product_name if self.item else ""
