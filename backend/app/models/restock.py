"""Shop restock order models - owned by Md Moniruzzaman.

MVC role: Model. The classes hold the order columns and the SQL for them.
"""

from sqlalchemy import ForeignKey, Integer, String, Text, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.product import Product

RESTOCK_STATUSES = ("PENDING", "APPROVED", "ORDERED", "RECEIVED", "CANCELLED")


class RestockOrder(Base, Model, TimestampMixin):
    __tablename__ = "restock_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    shop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    requested_by: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list["RestockItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items)

    @classmethod
    def all(
        cls,
        db: Session,
        *,
        status_filter: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list["RestockOrder"]:
        """SELECT the newest orders first, filtered by status and search text."""
        statement = select(cls).order_by(cls.created_at.desc(), cls.id.desc())
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(cls.order_number.like(pattern), cls.shop_name.like(pattern))
            )
        return list(db.scalars(statement.limit(limit)).all())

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
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    order: Mapped[RestockOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def sku(self) -> str:
        return self.product.sku if self.product else ""
