"""Customer return models (SaleReturn, SaleReturnItem) - Feature 4.

MVC role: Model. A return is always tied to one completed sale. Each return line
points at the sale line it comes from, so the quantity already returned can be
worked out with one query and a customer can never return more than was sold.
"""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location
from app.models.product import Product
from app.models.sale import Sale, SaleItem

REFUND_METHODS = ("CASH", "CARD", "MOBILE")


class SaleReturn(Base, Model, TimestampMixin):
    __tablename__ = "sale_returns"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_number: Mapped[str] = mapped_column(
        String(24), unique=True, nullable=False, index=True
    )
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), nullable=False, index=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    processed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    processed_by_name: Mapped[str] = mapped_column(String(120), nullable=False)

    refund_method: Mapped[str] = mapped_column(String(20), nullable=False, default="CASH")
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    sale: Mapped[Sale] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")
    items: Mapped[list["SaleReturnItem"]] = relationship(
        back_populates="sale_return",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SaleReturnItem.id",
    )

    @property
    def invoice_number(self) -> str:
        return self.sale.invoice_number if self.sale else ""

    @property
    def customer_name(self) -> str | None:
        return self.sale.customer_name if self.sale else None

    @property
    def location_name(self) -> str:
        return self.location.name if self.location else ""

    @property
    def total_units(self) -> int:
        return sum(item.quantity for item in self.items)

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    @classmethod
    def listing(
        cls,
        db: Session,
        *,
        sale_id: int | None = None,
        location_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list["SaleReturn"]:
        """SELECT the newest returns, filtered by sale, branch, dates or free text."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if sale_id is not None:
            statement = statement.where(cls.sale_id == sale_id)
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        if date_from is not None:
            statement = statement.where(cls.created_at >= datetime.combine(date_from, time.min))
        if date_to is not None:
            statement = statement.where(cls.created_at <= datetime.combine(date_to, time.max))
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.join(Sale, Sale.id == cls.sale_id).where(
                or_(
                    cls.return_number.like(pattern),
                    Sale.invoice_number.like(pattern),
                    Sale.customer_name.like(pattern),
                    cls.processed_by_name.like(pattern),
                )
            )
        return list(db.scalars(statement.limit(limit)).unique().all())

    @classmethod
    def returned_quantities(cls, db: Session, sale_id: int) -> dict[int, int]:
        """sale_item_id -> units already returned for that sale line."""
        rows = db.execute(
            select(SaleReturnItem.sale_item_id, func.coalesce(func.sum(SaleReturnItem.quantity), 0))
            .join(cls, cls.id == SaleReturnItem.return_id)
            .where(cls.sale_id == sale_id)
            .group_by(SaleReturnItem.sale_item_id)
        ).all()
        return {item_id: int(qty) for item_id, qty in rows}

    @classmethod
    def refunded_amounts(cls, db: Session, sale_id: int) -> dict[int, Decimal]:
        """sale_item_id -> money already refunded for that sale line."""
        rows = db.execute(
            select(SaleReturnItem.sale_item_id, func.coalesce(func.sum(SaleReturnItem.line_refund), 0))
            .join(cls, cls.id == SaleReturnItem.return_id)
            .where(cls.sale_id == sale_id)
            .group_by(SaleReturnItem.sale_item_id)
        ).all()
        return {item_id: Decimal(str(amount)) for item_id, amount in rows}

    @classmethod
    def totals_by_sale(cls, db: Session, sale_ids: list[int]) -> dict[int, tuple[Decimal, int]]:
        """sale_id -> (money refunded, units returned) for a batch of sales (one query)."""
        if not sale_ids:
            return {}
        rows = db.execute(
            select(
                cls.sale_id,
                func.coalesce(func.sum(SaleReturnItem.line_refund), 0),
                func.coalesce(func.sum(SaleReturnItem.quantity), 0),
            )
            .join(SaleReturnItem, SaleReturnItem.return_id == cls.id)
            .where(cls.sale_id.in_(sale_ids))
            .group_by(cls.sale_id)
        ).all()
        return {sid: (Decimal(str(amount)), int(units)) for sid, amount, units in rows}

    @classmethod
    def summary_between(
        cls,
        db: Session,
        start: date,
        end: date,
        *,
        location_id: int | None = None,
    ) -> tuple[int, Decimal]:
        """(number of returns, money refunded) processed between two dates."""
        statement = select(func.count(cls.id), func.coalesce(func.sum(cls.refund_amount), 0)).where(
            cls.created_at >= datetime.combine(start, time.min),
            cls.created_at <= datetime.combine(end, time.max),
        )
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        count, amount = db.execute(statement).one()
        return int(count or 0), Decimal(str(amount or 0))


class SaleReturnItem(Base):
    __tablename__ = "sale_return_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(
        ForeignKey("sale_returns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sale_item_id: Mapped[int] = mapped_column(
        ForeignKey("sale_items.id"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    # Snapshots so a return receipt never changes if the product is edited later.
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sku: Mapped[str] = mapped_column(String(40), nullable=False)
    unit_symbol: Mapped[str | None] = mapped_column(String(16), nullable=True)

    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    line_refund: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)

    sale_return: Mapped[SaleReturn] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")
    sale_item: Mapped[SaleItem] = relationship(lazy="joined")
