"""Stock count / adjustment model - owned by Md. Wasifur Rahman.

MVC role: Model. The class holds the count columns and its own SQL.

A count is a *proposal*: it records what was physically found at a location
next to what the system expected. A difference only changes the stock level
after the owner approves it.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location
from app.models.product import Product

PENDING = "PENDING"  # discrepancy found, waiting for the owner
APPROVED = "APPROVED"  # owner approved, stock level adjusted
REJECTED = "REJECTED"  # owner declined, stock level unchanged
MATCHED = "MATCHED"  # counted quantity equals the system, nothing to adjust
STATUSES = (PENDING, APPROVED, REJECTED, MATCHED)


class StockCount(Base, Model, TimestampMixin):
    """One physical stock count of a product at a location."""

    __tablename__ = "stock_counts"

    id: Mapped[int] = mapped_column(primary_key=True)
    count_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    system_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    counted_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    difference: Mapped[int] = mapped_column(Integer, nullable=False)

    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    counted_by: Mapped[str] = mapped_column(String(80), nullable=False)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default=PENDING)
    reviewed_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    product: Mapped[Product] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @property
    def location_name(self) -> str:
        return self.location.name if self.location else ""

    @classmethod
    def recent(
        cls,
        db: Session,
        *,
        product_id: int | None = None,
        location_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list["StockCount"]:
        """SELECT the newest counts, optionally for one product, location or status."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if product_id is not None:
            statement = statement.where(cls.product_id == product_id)
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        if status:
            statement = statement.where(cls.status == status)
        return list(db.scalars(statement.limit(limit)).all())

    @classmethod
    def pending_exists(cls, db: Session, product_id: int, location_id: int) -> bool:
        """SELECT 1 if this product already has an unreviewed count at the location."""
        statement = select(cls.id).where(
            cls.product_id == product_id,
            cls.location_id == location_id,
            cls.status == PENDING,
        )
        return db.scalar(statement.limit(1)) is not None

    @classmethod
    def pending_product_ids(cls, db: Session, location_id: int) -> set[int]:
        """SELECT the product ids with an unreviewed count at the location."""
        rows = db.scalars(
            select(cls.product_id).where(cls.location_id == location_id, cls.status == PENDING)
        ).all()
        return set(rows)

    @classmethod
    def pending_for_product(cls, db: Session, product_id: int) -> int:
        """COUNT the unreviewed counts of one product (any location)."""
        return cls.count_where(db, cls.product_id == product_id, cls.status == PENDING)
