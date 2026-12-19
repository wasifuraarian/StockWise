"""Purchase order and goods receiving models - Feature 12.

MVC role: Model. Each class owns the SQL that reads and writes its table.

Tables
------
purchase_orders       one order to one supplier (DRAFT -> SENT -> PARTIALLY_RECEIVED -> RECEIVED)
purchase_order_items  the product lines of an order, with the running received quantity
goods_receipts        one row per delivery the warehouse records against an order
goods_receipt_items   the quantities of each product that arrived in that delivery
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
    or_,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.catalog import Supplier
from app.models.location import Location
from app.models.product import Product

PO_STATUSES = ("DRAFT", "SENT", "PARTIALLY_RECEIVED", "RECEIVED", "CANCELLED")
# Statuses in which goods may still arrive.
RECEIVABLE_STATUSES = ("SENT", "PARTIALLY_RECEIVED")


class PurchaseOrder(Base, Model, TimestampMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    po_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id"), nullable=False, index=True
    )
    # Warehouse that receives the goods.
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="DRAFT", index=True
    )
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(String(30), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Set when the order was created from a supplier quotation (Feature 11).
    # Plain integer on purpose: no foreign key, so this feature works without the RFQ tables.
    rfq_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    created_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sent_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PurchaseOrderItem.id",
    )
    receipts: Mapped[list["GoodsReceipt"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="GoodsReceipt.id",
    )

    # ------------------------------------------------------------------ #
    # Calculated values
    # ------------------------------------------------------------------ #
    @property
    def supplier_name(self) -> str:
        return self.supplier.name if self.supplier else ""

    @property
    def location_name(self) -> str:
        return self.location.name if self.location else ""

    @property
    def total_amount(self) -> Decimal:
        return sum((item.line_total for item in self.items), Decimal("0.00"))

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @property
    def total_received_quantity(self) -> int:
        return sum(item.received_quantity for item in self.items)

    @property
    def is_fully_received(self) -> bool:
        return bool(self.items) and all(
            item.received_quantity >= item.quantity for item in self.items
        )

    # ------------------------------------------------------------------ #
    # Reads (SQL)
    # ------------------------------------------------------------------ #
    @classmethod
    def all(
        cls,
        db: Session,
        *,
        status_filter: str | None = None,
        supplier_id: int | None = None,
        search: str | None = None,
        limit: int = 200,
    ) -> list["PurchaseOrder"]:
        """SELECT the newest orders first, filtered by status, supplier and search text."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        if supplier_id is not None:
            statement = statement.where(cls.supplier_id == supplier_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            by_supplier = select(Supplier.id).where(Supplier.name.like(pattern))
            statement = statement.where(
                or_(cls.po_number.like(pattern), cls.supplier_id.in_(by_supplier))
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def find_for_update(cls, db: Session, order_id: int) -> "PurchaseOrder | None":
        """SELECT one order and lock its row, so two receivings cannot double-count stock."""
        return db.get(cls, order_id, with_for_update=True)


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    received_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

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
    def line_total(self) -> Decimal:
        return (Decimal(self.unit_price or 0) * self.quantity).quantize(Decimal("0.01"))

    @property
    def remaining_quantity(self) -> int:
        return max(0, self.quantity - self.received_quantity)


class GoodsReceipt(Base, Model, TimestampMixin):
    """One delivery recorded by the warehouse against a purchase order."""

    __tablename__ = "goods_receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    received_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    delivery_note: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    on_time: Mapped[bool] = mapped_column(nullable=False, default=True)

    order: Mapped[PurchaseOrder] = relationship(back_populates="receipts")
    items: Mapped[list["GoodsReceiptItem"]] = relationship(
        back_populates="receipt",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="GoodsReceiptItem.id",
    )

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)


class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(
        ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_item_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_order_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    receipt: Mapped[GoodsReceipt] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""
