"""POS Billing models (Sale, SaleItem, SalePayment).

MVC role: Model. Each class owns its columns and table queries.
"""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location
from app.models.product import Product
from app.models.user import User

SALE_STATUSES = ("COMPLETED", "VOIDED")
PAYMENT_METHODS = ("CASH", "CARD", "MOBILE")
DISCOUNT_TYPES = ("NONE", "AMOUNT", "PERCENT")


class Sale(Base, Model, TimestampMixin):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[str] = mapped_column(
        String(24), unique=True, nullable=False, index=True
    )
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    cashier_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cashier_name: Mapped[str] = mapped_column(String(120), nullable=False)

    customer_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="COMPLETED", index=True
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    discount_type: Mapped[str] = mapped_column(String(15), nullable=False, default="NONE")
    discount_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=0)
    vat_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    change_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    void_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    voided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    location: Mapped[Location] = relationship(lazy="joined")
    cashier: Mapped[User | None] = relationship(lazy="joined")
    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SaleItem.id",
    )
    payments: Mapped[list["SalePayment"]] = relationship(
        back_populates="sale",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SalePayment.id",
    )

    @property
    def location_name(self) -> str:
        return self.location.name if self.location else ""

    @property
    def total_items(self) -> int:
        return sum(item.quantity for item in self.items)

    @property
    def payment_summary(self) -> str:
        methods = []
        for p in self.payments:
            if p.method not in methods:
                methods.append(p.method)
        return " + ".join(methods) if methods else ""

    @classmethod
    def listing(
        cls,
        db: Session,
        *,
        location_id: int | None = None,
        status: str | None = None,
        payment_method: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
        cashier_user_id: int | None = None,
        limit: int = 100,
    ) -> list["Sale"]:
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if cashier_user_id is not None:
            statement = statement.where(cls.cashier_user_id == cashier_user_id)
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        if status:
            statement = statement.where(cls.status == status.upper())
        if date_from is not None:
            statement = statement.where(cls.created_at >= datetime.combine(date_from, time.min))
        if date_to is not None:
            statement = statement.where(cls.created_at <= datetime.combine(date_to, time.max))
        if payment_method:
            statement = statement.join(SalePayment, SalePayment.sale_id == cls.id).where(
                SalePayment.method == payment_method.upper()
            )
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    cls.invoice_number.like(pattern),
                    cls.customer_name.like(pattern),
                    cls.customer_phone.like(pattern),
                    cls.cashier_name.like(pattern),
                )
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def cashiers(cls, db: Session) -> list[tuple[int, str]]:
        """SELECT every (user id, name) that has rung up a sale - feeds the cashier filter."""
        rows = db.execute(
            select(cls.cashier_user_id, func.max(cls.cashier_name))
            .where(cls.cashier_user_id.is_not(None))
            .group_by(cls.cashier_user_id)
            .order_by(func.max(cls.cashier_name))
        ).all()
        return [(int(user_id), name) for user_id, name in rows]

    @classmethod
    def completed_since(
        cls,
        db: Session,
        start_dt: datetime,
        *,
        location_id: int | None = None,
    ) -> list["Sale"]:
        """SELECT completed sales since start_dt (used for demand forecasting)."""
        statement = (
            select(cls)
            .where(cls.status == "COMPLETED", cls.created_at >= start_dt)
            .order_by(cls.created_at.asc())
        )
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        return list(db.scalars(statement).unique().all())


class SaleItem(Base):
    __tablename__ = "sale_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    # Snapshots so receipts and reports stay accurate even if the product changes later.
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sku: Mapped[str] = mapped_column(String(40), nullable=False)
    unit_symbol: Mapped[str | None] = mapped_column(String(16), nullable=True)

    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    line_discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")


class SalePayment(Base):
    __tablename__ = "sale_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(80), nullable=True)

    sale: Mapped[Sale] = relationship(back_populates="payments")
