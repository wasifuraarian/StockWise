"""Returns to supplier - Feature 20, owned by Mehedi Hasan Somoy.

MVC role: Model. A return sends damaged or expired goods back to a supplier.
The units leave the stock of one location and the value becomes a credit that
reduces what the shop still owes that supplier (see supplier_ledger).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.alert import StockBatch  # noqa: F401 (registers the FK target table stock_batches)
from app.models.base import Model, TimestampMixin
from app.models.catalog import Supplier
from app.models.location import Location
from app.models.product import Product
from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem

DAMAGED, EXPIRED = "DAMAGED", "EXPIRED"
RETURN_REASONS = (DAMAGED, EXPIRED)
# Purchase orders that really went to the supplier (not drafts or cancelled ones).
SENT_STATUSES = ("SENT", "PARTIALLY_RECEIVED", "RECEIVED")


class SupplierReturn(Base, Model, TimestampMixin):
    __tablename__ = "supplier_returns"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    # Where the units were taken from.
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(12), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    returned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")
    items: Mapped[list["SupplierReturnItem"]] = relationship(
        back_populates="supplier_return", cascade="all, delete-orphan", lazy="selectin",
        order_by="SupplierReturnItem.id",
    )

    @property
    def supplier_name(self) -> str:
        return self.supplier.name if self.supplier else ""

    @property
    def location_name(self) -> str:
        return self.location.name if self.location else ""

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @classmethod
    def all(
        cls, db: Session, *, supplier_id: int | None = None, reason: str | None = None, limit: int = 200
    ) -> list["SupplierReturn"]:
        """SELECT the newest returns first."""
        statement = select(cls).order_by(cls.returned_at.desc(), cls.id.desc())
        if supplier_id is not None:
            statement = statement.where(cls.supplier_id == supplier_id)
        if reason:
            statement = statement.where(cls.reason == reason.upper())
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def credit_totals(cls, db: Session) -> dict[int, Decimal]:
        """supplier id -> total value returned so far (the credit against their invoices)."""
        rows = db.execute(
            select(cls.supplier_id, func.coalesce(func.sum(cls.total_amount), 0)).group_by(cls.supplier_id)
        ).all()
        return {supplier_id: Decimal(total) for supplier_id, total in rows}

    @classmethod
    def for_supplier(cls, db: Session, supplier_id: int) -> list["SupplierReturn"]:
        return cls.all(db, supplier_id=supplier_id, limit=500)

    @classmethod
    def purchased_product_ids(cls, db: Session, supplier_id: int) -> set[int]:
        """SELECT the products this supplier has been ordered from (orders already sent)."""
        statement = (
            select(PurchaseOrderItem.product_id)
            .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.order_id)
            .where(PurchaseOrder.supplier_id == supplier_id, PurchaseOrder.status.in_(SENT_STATUSES))
            .distinct()
        )
        return set(db.scalars(statement).all())

    @classmethod
    def last_order_price(cls, db: Session, supplier_id: int, product_id: int) -> Decimal | None:
        """SELECT the price on the newest sent purchase order of this product from this supplier."""
        statement = (
            select(PurchaseOrderItem.unit_price)
            .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.order_id)
            .where(
                PurchaseOrder.supplier_id == supplier_id,
                PurchaseOrderItem.product_id == product_id,
                PurchaseOrder.status.in_(SENT_STATUSES),
            )
            .order_by(PurchaseOrder.id.desc())
            .limit(1)
        )
        price = db.scalar(statement)
        return None if price is None else Decimal(price)


class SupplierReturnItem(Base):
    __tablename__ = "supplier_return_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(
        ForeignKey("supplier_returns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True
    )
    batch_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    supplier_return: Mapped[SupplierReturn] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @property
    def line_total(self) -> Decimal:
        return (Decimal(self.unit_price or 0) * self.quantity).quantize(Decimal("0.01"))
