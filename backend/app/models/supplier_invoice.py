"""Supplier invoices and payments - Feature 18, owned by Mehedi Hasan Somoy.

MVC role: Model. Each class owns the SQL that reads and writes its table.

Tables
------
supplier_invoices        one bill from a supplier for one purchase order
supplier_invoice_items   its lines, each with what the purchase order and the warehouse say
supplier_payments        money paid against an invoice (bank transfer or bKash)

An invoice is checked against its purchase order and the goods actually received.
A clean one is APPROVED straight away; one with a quantity or price mismatch is
FLAGGED until the owner accepts or rejects it. Only APPROVED invoices are owed.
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
    func,
    or_,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.catalog import Supplier
from app.models.product import Product

FLAGGED, APPROVED, REJECTED = "FLAGGED", "APPROVED", "REJECTED"
INVOICE_STATUSES = (FLAGGED, APPROVED, REJECTED)

BANK_TRANSFER, BKASH = "BANK_TRANSFER", "BKASH"
PAYMENT_METHODS = (BANK_TRANSFER, BKASH)
PENDING, COMPLETED, FAILED = "PENDING", "COMPLETED", "FAILED"

ZERO = Decimal("0.00")


class SupplierInvoice(Base, Model, TimestampMixin):
    __tablename__ = "supplier_invoices"
    __table_args__ = (
        UniqueConstraint("supplier_id", "supplier_invoice_number", name="uq_supplier_invoice_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    # The number printed on the supplier's own bill.
    supplier_invoice_number: Mapped[str] = mapped_column(String(60), nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=False, index=True
    )
    po_number: Mapped[str] = mapped_column(String(20), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=FLAGGED, index=True)
    discrepancy_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    supplier: Mapped[Supplier] = relationship(lazy="joined")
    items: Mapped[list["SupplierInvoiceItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", lazy="selectin",
        order_by="SupplierInvoiceItem.id",
    )
    payments: Mapped[list["SupplierPayment"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", lazy="selectin",
        order_by="SupplierPayment.id",
    )

    @property
    def supplier_name(self) -> str:
        return self.supplier.name if self.supplier else ""

    @property
    def supplier_phone(self) -> str | None:
        return self.supplier.phone if self.supplier else None

    @property
    def flagged_lines(self) -> int:
        return sum(1 for item in self.items if item.issue)

    @property
    def paid_amount(self) -> Decimal:
        """Money really paid: only COMPLETED payments count."""
        return sum((p.amount for p in self.payments if p.status == COMPLETED), ZERO)

    @classmethod
    def all(
        cls,
        db: Session,
        *,
        status_filter: str | None = None,
        supplier_id: int | None = None,
        search: str | None = None,
        limit: int = 300,
    ) -> list["SupplierInvoice"]:
        """SELECT the newest invoices first, filtered by status, supplier and search text."""
        statement = select(cls).order_by(cls.invoice_date.desc(), cls.id.desc())
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        if supplier_id is not None:
            statement = statement.where(cls.supplier_id == supplier_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    cls.invoice_number.like(pattern),
                    cls.supplier_invoice_number.like(pattern),
                    cls.po_number.like(pattern),
                    cls.supplier_id.in_(select(Supplier.id).where(Supplier.name.like(pattern))),
                )
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def approved_for(cls, db: Session, supplier_ids: list[int]) -> list["SupplierInvoice"]:
        """SELECT every APPROVED invoice of these suppliers, oldest first (credit goes to the oldest)."""
        if not supplier_ids:
            return []
        statement = (
            select(cls)
            .where(cls.supplier_id.in_(supplier_ids), cls.status == APPROVED)
            .order_by(cls.invoice_date, cls.id)
        )
        return list(db.scalars(statement).unique().all())

    @classmethod
    def flagged_totals(cls, db: Session) -> dict[int, Decimal]:
        """supplier id -> total of invoices still waiting for review."""
        rows = db.execute(
            select(cls.supplier_id, func.coalesce(func.sum(cls.total_amount), 0))
            .where(cls.status == FLAGGED)
            .group_by(cls.supplier_id)
        ).all()
        return {supplier_id: Decimal(total) for supplier_id, total in rows}

    @classmethod
    def supplier_ids_with_invoices(cls, db: Session) -> set[int]:
        return set(db.scalars(select(cls.supplier_id).distinct()).all())

    @classmethod
    def billed_quantities(
        cls, db: Session, order_id: int, exclude_id: int | None = None
    ) -> dict[int, int]:
        """product id -> units already invoiced against this order (rejected invoices do not count)."""
        statement = (
            select(SupplierInvoiceItem.product_id, func.sum(SupplierInvoiceItem.quantity))
            .join(cls, cls.id == SupplierInvoiceItem.invoice_id)
            .where(cls.purchase_order_id == order_id, cls.status != REJECTED)
            .group_by(SupplierInvoiceItem.product_id)
        )
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return {product_id: int(total) for product_id, total in db.execute(statement).all()}

    @classmethod
    def number_taken(cls, db: Session, supplier_id: int, supplier_invoice_number: str) -> bool:
        statement = select(cls.id).where(
            cls.supplier_id == supplier_id,
            func.lower(cls.supplier_invoice_number) == supplier_invoice_number.lower(),
        )
        return db.scalar(statement.limit(1)) is not None

    @classmethod
    def find_for_update(cls, db: Session, invoice_id: int) -> "SupplierInvoice | None":
        """SELECT one invoice and lock its row, so two payments cannot both pass the balance check."""
        return db.get(cls, invoice_id, with_for_update=True)


class SupplierInvoiceItem(Base):
    __tablename__ = "supplier_invoice_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("supplier_invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # What the purchase order and the warehouse said when the invoice was checked.
    po_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    received_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    po_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    issue: Mapped[str | None] = mapped_column(String(255), nullable=True)

    invoice: Mapped[SupplierInvoice] = relationship(back_populates="items")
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


class SupplierPayment(Base, Model, TimestampMixin):
    __tablename__ = "supplier_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    payment_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("supplier_invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default=PENDING)
    # Bank transfer: the bank's reference number. bKash: the transaction id (trxID).
    reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    bank_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    wallet_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    paid_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    invoice: Mapped[SupplierInvoice] = relationship(back_populates="payments")

    @classmethod
    def find_for_update(cls, db: Session, payment_id: int) -> "SupplierPayment | None":
        return db.get(cls, payment_id, with_for_update=True)
