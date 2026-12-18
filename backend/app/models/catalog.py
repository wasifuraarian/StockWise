"""Category, Brand and Unit models - owned by Tadline Kabir.

MVC role: Model. Each class owns the SQL that reads and writes its table.
"""

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database.base import Base
from app.models.base import Model, TimestampMixin


class NamedRecord(Model):
    """Data logic shared by catalog tables that only need a unique name."""

    @classmethod
    def all(cls, db: Session) -> list:
        """SELECT every row ordered by name."""
        return list(db.scalars(select(cls).order_by(cls.name)).all())

    @classmethod
    def find_by_name(cls, db: Session, name: str, exclude_id: int | None = None):
        """SELECT one row by its unique name (optionally ignoring one id)."""
        statement = select(cls).where(cls.name == name)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()

    @classmethod
    def name_exists(cls, db: Session, name: str, exclude_id: int | None = None) -> bool:
        return cls.find_by_name(db, name, exclude_id=exclude_id) is not None


class Category(Base, NamedRecord, TimestampMixin):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Brand(Base, NamedRecord, TimestampMixin):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Unit(Base, Model, TimestampMixin):
    """Measuring unit of a product, e.g. Piece / pc, Kilogram / kg."""

    __tablename__ = "units"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)

    @classmethod
    def all(cls, db: Session) -> list["Unit"]:
        """SELECT every unit ordered by name."""
        return list(db.scalars(select(cls).order_by(cls.name)).all())

    @classmethod
    def find_by_name(cls, db: Session, name: str, exclude_id: int | None = None):
        statement = select(cls).where(cls.name == name)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()

    @classmethod
    def find_by_symbol(cls, db: Session, symbol: str, exclude_id: int | None = None):
        statement = select(cls).where(cls.symbol == symbol)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()

    @classmethod
    def name_exists(cls, db: Session, name: str, exclude_id: int | None = None) -> bool:
        return cls.find_by_name(db, name, exclude_id=exclude_id) is not None

    @classmethod
    def symbol_exists(
        cls, db: Session, symbol: str, exclude_id: int | None = None
    ) -> bool:
        return cls.find_by_symbol(db, symbol, exclude_id=exclude_id) is not None

class Supplier(Base, Model, TimestampMixin):
    """A supplier profile: contact info, payment terms and delivery record."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    contact_person: Mapped[str | None] = mapped_column(String(100), nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Net 30"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_deliveries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    on_time_deliveries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    @property
    def rating(self) -> float:
        """0-5 rating = share of on-time deliveries x 5 (0 when no deliveries)."""
        if not self.total_deliveries:
            return 0.0
        return round(self.on_time_deliveries / self.total_deliveries * 5, 2)

    @classmethod
    def search(cls, db: Session, term: str | None = None, active: bool | None = None):
        """SELECT suppliers, optionally filtered by text and active flag."""
        from app.models.product import Product  # local import: avoids circular import

        statement = select(cls).order_by(cls.name)
        if active is not None:
            statement = statement.where(cls.is_active == active)
        if term and term.strip():
            like = f"%{term.strip()}%"
            by_product = (
                select(SupplierProduct.supplier_id)
                .join(Product, Product.id == SupplierProduct.product_id)
                .where(Product.name.ilike(like))
            )
            statement = statement.where(
                or_(
                    cls.name.ilike(like),
                    cls.code.ilike(like),
                    cls.contact_person.ilike(like),
                    cls.email.ilike(like),
                    cls.phone.ilike(like),
                    cls.id.in_(by_product),
                )
            )
        return list(db.scalars(statement).all())

    @classmethod
    def find_by_name(cls, db: Session, name: str, exclude_id: int | None = None):
        statement = select(cls).where(func.lower(cls.name) == name.lower())
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()

    @classmethod
    def find_by_email(cls, db: Session, email: str, exclude_id: int | None = None):
        statement = select(cls).where(func.lower(cls.email) == email.lower())
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()

    @classmethod
    def name_exists(cls, db: Session, name: str, exclude_id: int | None = None) -> bool:
        return cls.find_by_name(db, name, exclude_id=exclude_id) is not None

    @classmethod
    def email_exists(
        cls, db: Session, email: str, exclude_id: int | None = None
    ) -> bool:
        return cls.find_by_email(db, email, exclude_id=exclude_id) is not None

    def record_delivery(self, db: Session, on_time: bool) -> "Supplier":
        """UPDATE the delivery counters. Feature 12 (goods receiving) calls this."""
        return self.update(
            db,
            {
                "total_deliveries": self.total_deliveries + 1,
                "on_time_deliveries": self.on_time_deliveries + (1 if on_time else 0),
            },
        )


class SupplierProduct(Base, Model, TimestampMixin):
    """A product a supplier can supply, with the supplier's own price and lead time."""

    __tablename__ = "supplier_products"
    __table_args__ = (
        UniqueConstraint("supplier_id", "product_id", name="uq_supplier_product"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    supplier_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    @classmethod
    def find_link(cls, db: Session, supplier_id: int, product_id: int):
        return db.scalars(
            select(cls).where(
                cls.supplier_id == supplier_id, cls.product_id == product_id
            )
        ).first()

    @classmethod
    def rows_for_supplier(cls, db: Session, supplier_id: int) -> list[tuple]:
        """SELECT (link, product) pairs for one supplier, ordered by product name."""
        from app.models.product import Product  # local import: avoids circular import

        statement = (
            select(cls, Product)
            .join(Product, Product.id == cls.product_id)
            .where(cls.supplier_id == supplier_id)
            .order_by(Product.name)
        )
        return list(db.execute(statement).all())

    @classmethod
    def counts_by_supplier(cls, db: Session) -> dict[int, int]:
        """SELECT how many products each supplier supplies."""
        statement = select(cls.supplier_id, func.count(cls.id)).group_by(
            cls.supplier_id
        )
        return {sid: total for sid, total in db.execute(statement).all()}

    @classmethod
    def delete_for_supplier(cls, db: Session, supplier_id: int) -> None:
        """DELETE every product link of a supplier."""
        for link in db.scalars(select(cls).where(cls.supplier_id == supplier_id)).all():
            db.delete(link)
        db.commit()

