"""Product model - owned by Md. Wasifur Rahman (Product Catalogue).

MVC role: Model. The class holds the product columns and the SQL that reads
and writes them.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.catalog import Brand, Category, Unit


def _track_expiry_default(context) -> bool:
    """Products inserted with an expiry date are expiry-tracked unless told otherwise."""
    return context.get_current_parameters().get("expiry_date") is not None


class Product(Base, Model, TimestampMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), nullable=True
    )
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id"), nullable=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), nullable=True)

    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Expiry tracking settings: on/off, and how many days before the date it counts as "expiring".
    track_expiry: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=_track_expiry_default, server_default=text("0")
    )
    expiry_alert_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default=text("30")
    )
    # Product photograph, stored as a small "data:image/...;base64,..." string.
    photo: Mapped[str | None] = mapped_column(
        Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped[Category | None] = relationship(lazy="joined")
    brand: Mapped[Brand | None] = relationship(lazy="joined")
    unit: Mapped[Unit | None] = relationship(lazy="joined")

    @property
    def category_name(self) -> str | None:
        return self.category.name if self.category else None

    @property
    def brand_name(self) -> str | None:
        return self.brand.name if self.brand else None

    @property
    def unit_symbol(self) -> str | None:
        return self.unit.symbol if self.unit else None

    @property
    def days_to_expiry(self) -> int | None:
        """Days until the expiry date (negative once it has passed); None when not tracked."""
        if not self.track_expiry or self.expiry_date is None:
            return None
        return (self.expiry_date - date.today()).days

    @property
    def expiry_status(self) -> str:
        """NOT_TRACKED | NO_DATE | OK | EXPIRING | EXPIRED."""
        if not self.track_expiry:
            return "NOT_TRACKED"
        days = self.days_to_expiry
        if days is None:
            return "NO_DATE"
        if days < 0:
            return "EXPIRED"
        if days <= self.expiry_alert_days:
            return "EXPIRING"
        return "OK"

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.reorder_level

    @property
    def is_out_of_stock(self) -> bool:
        return self.stock_quantity <= 0

    # ------------------------------------------------------------------ #
    # Stock changes (applied in memory; the caller's save() commits them)
    # ------------------------------------------------------------------ #
    def adjust_stock(self, delta: int) -> None:
        """Add (or remove, if negative) units from the stock level."""
        self.stock_quantity += delta

    def set_stock(self, quantity: int) -> None:
        """Replace the stock level, e.g. after a physical count."""
        self.stock_quantity = quantity

    # ------------------------------------------------------------------ #
    # Data logic (SQL)
    # ------------------------------------------------------------------ #
    @classmethod
    def all(
        cls,
        db: Session,
        *,
        search: str | None = None,
        category_id: int | None = None,
        brand_id: int | None = None,
        unit_id: int | None = None,
        low_stock: bool = False,
        expiry: str | None = None,
        include_inactive: bool = False,
        only_inactive: bool = False,
    ) -> list["Product"]:
        """SELECT the catalogue with the filters the controller asks for.

        expiry is one of: tracked, expiring (soon or already expired), expired.
        """
        statement = select(cls).order_by(cls.name)
        if only_inactive:
            statement = statement.where(cls.is_active.is_(False))
        elif not include_inactive:
            statement = statement.where(cls.is_active.is_(True))
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    cls.name.like(pattern),
                    cls.sku.like(pattern),
                    cls.description.like(pattern),
                )
            )
        if category_id is not None:
            statement = statement.where(cls.category_id == category_id)
        if brand_id is not None:
            statement = statement.where(cls.brand_id == brand_id)
        if unit_id is not None:
            statement = statement.where(cls.unit_id == unit_id)
        if low_stock:
            statement = statement.where(cls.stock_quantity <= cls.reorder_level)
        if expiry:
            statement = statement.where(cls.track_expiry.is_(True))
        products = list(db.scalars(statement).all())
        # Expiry windows depend on each product's own alert days, so they are
        # applied here instead of in SQL (portable across MySQL and MariaDB).
        if expiry == "expired":
            products = [p for p in products if p.expiry_status == "EXPIRED"]
        elif expiry == "expiring":
            products = [p for p in products if p.expiry_status in ("EXPIRING", "EXPIRED")]
        return products

    @classmethod
    def sku_exists(cls, db: Session, sku: str, exclude_id: int | None = None) -> bool:
        """SELECT 1 if another product already uses this SKU."""
        statement = select(cls.id).where(cls.sku == sku)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalar(statement) is not None

    @classmethod
    def expiry_counts(cls, db: Session) -> dict:
        """SELECT the expiry-tracked products and count the expiring / expired ones."""
        tracked = list(
            db.scalars(
                select(cls).where(cls.is_active.is_(True), cls.track_expiry.is_(True))
            ).all()
        )
        return {
            "tracked": len(tracked),
            "expiring": sum(1 for p in tracked if p.expiry_status == "EXPIRING"),
            "expired": sum(1 for p in tracked if p.expiry_status == "EXPIRED"),
        }

    @classmethod
    def stock_summary(cls, db: Session) -> dict:
        """SELECT the dashboard totals for active products."""
        active = cls.is_active.is_(True)
        total_units = db.scalar(
            select(func.coalesce(func.sum(cls.stock_quantity), 0)).where(active)
        )
        return {
            "total_products": cls.count_where(db, active),
            "low_stock": cls.count_where(
                db,
                active,
                cls.stock_quantity > 0,
                cls.stock_quantity <= cls.reorder_level,
            ),
            "out_of_stock": cls.count_where(db, active, cls.stock_quantity <= 0),
            "total_units": int(total_units or 0),
        }
