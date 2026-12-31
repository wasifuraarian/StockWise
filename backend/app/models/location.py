"""Stock locations (warehouses and shop branches) - owned by Md. Wasifur Rahman.

MVC role: Model. A stock count is always taken at one location, so this
module knows which locations exist and how much of a product sits at each.

How quantities are tracked
--------------------------
`products.stock_quantity` stays the company-wide total that the rest of the
system (restock orders, dashboard, low-stock alerts) already uses.
`location_stocks` records the quantity held at every *non-primary* location.
The primary location (the central warehouse) holds the remainder:

    primary quantity = products.stock_quantity - sum(quantity at the other locations)

so existing data, opening stock and restock receipts keep working without any
migration of quantities.
"""

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.product import Product

WAREHOUSE = "WAREHOUSE"
SHOP = "SHOP"

DEFAULT_LOCATIONS = (
    ("Main Warehouse", WAREHOUSE, True),
    ("StockWise Dhanmondi Branch", SHOP, False),
    ("StockWise Uttara Branch", SHOP, False),
)


class Location(Base, Model, TimestampMixin):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default=SHOP)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Shop & Staff Management: contact details shown on the branch card.
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)

    @classmethod
    def find_by_name(cls, db: Session, name: str) -> "Location | None":
        """SELECT one location by its (case-insensitive) name."""
        return db.scalars(select(cls).where(func.lower(cls.name) == name.strip().lower())).first()

    @classmethod
    def all(cls, db: Session, *, include_inactive: bool = False) -> list["Location"]:
        """SELECT the locations, primary warehouse first."""
        statement = select(cls).order_by(cls.is_primary.desc(), cls.name)
        if not include_inactive:
            statement = statement.where(cls.is_active.is_(True))
        return list(db.scalars(statement).all())

    @classmethod
    def ensure_defaults(cls, db: Session, *, commit: bool = True) -> list["Location"]:
        """Create the starter warehouse and branches the first time they are needed."""
        if cls.count_all(db) == 0:
            for name, kind, primary in DEFAULT_LOCATIONS:
                db.add(cls(name=name, kind=kind, is_primary=primary))
            if commit:
                db.commit()
            else:
                db.flush()
        return cls.all(db)


class LocationStock(Base, Model, TimestampMixin):
    """Quantity of one product held at one non-primary location."""

    __tablename__ = "location_stocks"
    __table_args__ = (UniqueConstraint("location_id", "product_id", name="uq_location_product"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    location: Mapped[Location] = relationship(lazy="joined")

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    @classmethod
    def find_row(cls, db: Session, location_id: int, product_id: int) -> "LocationStock | None":
        return db.scalar(
            select(cls).where(cls.location_id == location_id, cls.product_id == product_id)
        )

    @classmethod
    def _held_elsewhere(cls, db: Session, product_id: int) -> int:
        """SELECT SUM(quantity) held at every non-primary location."""
        return int(
            db.scalar(
                select(func.coalesce(func.sum(cls.quantity), 0)).where(
                    cls.product_id == product_id
                )
            )
            or 0
        )

    @classmethod
    def quantity_at(cls, db: Session, product: Product, location: Location) -> int:
        """The system's recorded quantity of one product at one location."""
        if location.is_primary:
            return max(0, product.stock_quantity - cls._held_elsewhere(db, product.id))
        row = cls.find_row(db, location.id, product.id)
        return row.quantity if row else 0

    @classmethod
    def quantity_map(
        cls, db: Session, location: Location, products: list[Product]
    ) -> dict[int, int]:
        """product id -> recorded quantity at the location (two queries, any number of products)."""
        if location.is_primary:
            held = dict(
                db.execute(select(cls.product_id, func.sum(cls.quantity)).group_by(cls.product_id)).all()
            )
            return {p.id: max(0, p.stock_quantity - int(held.get(p.id, 0) or 0)) for p in products}
        rows = db.execute(
            select(cls.product_id, cls.quantity).where(cls.location_id == location.id)
        ).all()
        stored = {product_id: quantity for product_id, quantity in rows}
        return {p.id: stored.get(p.id, 0) for p in products}

    @classmethod
    def total_units(cls, db: Session, location: Location) -> int:
        """All units of all products recorded at one location."""
        if location.is_primary:
            total = db.scalar(select(func.coalesce(func.sum(Product.stock_quantity), 0))) or 0
            held = db.scalar(select(func.coalesce(func.sum(cls.quantity), 0))) or 0
            return max(0, int(total) - int(held))
        return int(
            db.scalar(
                select(func.coalesce(func.sum(cls.quantity), 0)).where(cls.location_id == location.id)
            )
            or 0
        )

    # ------------------------------------------------------------------ #
    # Writes (applied in memory; the caller's save() commits them)
    # ------------------------------------------------------------------ #
    @classmethod
    def apply_delta(cls, db: Session, product: Product, location: Location, delta: int) -> None:
        """Move the product total by delta and record where the change happened."""
        from app.models.batch_moves import trim_batches

        product.adjust_stock(delta)
        if location.is_primary:
            if delta < 0:
                trim_batches(db, product.id, location.id, cls.quantity_at(db, product, location))
            return
        row = cls.find_row(db, location.id, product.id)
        if row is None:
            row = cls(location_id=location.id, product_id=product.id, quantity=0)
        row.quantity += delta
        db.add(row)
        if delta < 0:
            trim_batches(db, product.id, location.id, row.quantity)
