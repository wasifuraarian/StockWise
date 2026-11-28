"""Stock count / adjustment model - owned by Md. Wasifur Rahman.

MVC role: Model. The class holds the count columns and its own SQL.
"""

from sqlalchemy import ForeignKey, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.product import Product


class StockCount(Base, Model, TimestampMixin):
    """One physical stock count that adjusts the product's stock level."""

    __tablename__ = "stock_counts"

    id: Mapped[int] = mapped_column(primary_key=True)
    count_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    system_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    counted_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    difference: Mapped[int] = mapped_column(Integer, nullable=False)

    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    counted_by: Mapped[str] = mapped_column(String(80), nullable=False)

    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""

    @classmethod
    def recent(
        cls, db: Session, *, product_id: int | None = None, limit: int = 50
    ) -> list["StockCount"]:
        """SELECT the newest counts, optionally for one product."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if product_id is not None:
            statement = statement.where(cls.product_id == product_id)
        return list(db.scalars(statement.limit(limit)).all())
