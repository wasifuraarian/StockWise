"""Persisted low-stock and expiry alerts (MVC Model).

Three tables:

* alerts           - the notifications (raised automatically by Alert.synchronize)
* stock_thresholds - a minimum quantity for one product at one location. Without one,
                     the product's own reorder level applies to every location.
* stock_batches    - a delivered batch of an expiry-tracked product with its own expiry
                     date. Products that have batches are checked batch by batch; products
                     without batches still use the single expiry date on the product.
"""

from datetime import date, datetime
from types import SimpleNamespace

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.product import Product
from app.models.location import Location, LocationStock


class StockThreshold(Base, Model, TimestampMixin):
    """The minimum quantity wanted for one product at one location."""

    __tablename__ = "stock_thresholds"
    __table_args__ = (UniqueConstraint("location_id", "product_id", name="uq_threshold_location_product"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    min_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    @classmethod
    def lookup(cls, db: Session) -> dict[tuple[int, int], int]:
        """(product id, location id) -> minimum quantity, for every threshold."""
        rows = db.execute(select(cls.product_id, cls.location_id, cls.min_quantity)).all()
        return {(product_id, location_id): minimum for product_id, location_id, minimum in rows}

    @classmethod
    def for_location(cls, db: Session, location_id: int) -> list["StockThreshold"]:
        return list(db.scalars(select(cls).where(cls.location_id == location_id)).all())

    @classmethod
    def find_row(cls, db: Session, location_id: int, product_id: int) -> "StockThreshold | None":
        return db.scalar(select(cls).where(cls.location_id == location_id, cls.product_id == product_id))


class StockBatch(Base, Model, TimestampMixin):
    """A batch of an expiry-tracked product held at one location."""

    __tablename__ = "stock_batches"
    __table_args__ = (
        UniqueConstraint("product_id", "location_id", "batch_number", name="uq_batch_product_location_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    received_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    product: Mapped[Product] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")

    @property
    def days_to_expiry(self) -> int:
        return (self.expiry_date - date.today()).days

    @property
    def status(self) -> str:
        """EMPTY (no units left), EXPIRED, EXPIRING or OK."""
        if self.quantity <= 0:
            return "EMPTY"
        if self.days_to_expiry < 0:
            return "EXPIRED"
        if self.days_to_expiry <= self.product.expiry_alert_days:
            return "EXPIRING"
        return "OK"

    @classmethod
    def listing(cls, db: Session, *, product_id: int | None = None, location_id: int | None = None) -> list["StockBatch"]:
        """Batches, the ones that expire first at the top."""
        statement = select(cls).order_by(cls.expiry_date, cls.id)
        if product_id is not None:
            statement = statement.where(cls.product_id == product_id)
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        return list(db.scalars(statement).unique().all())

    @classmethod
    def live_by_pair(cls, db: Session) -> dict[tuple[int, int], list["StockBatch"]]:
        """(product id, location id) -> the batches that still have units."""
        pairs: dict[tuple[int, int], list[StockBatch]] = {}
        for batch in db.scalars(select(cls).where(cls.quantity > 0)).unique().all():
            pairs.setdefault((batch.product_id, batch.location_id), []).append(batch)
        return pairs

    @classmethod
    def number_exists(
        cls, db: Session, product_id: int, location_id: int, batch_number: str, exclude_id: int | None = None
    ) -> bool:
        statement = select(cls.id).where(
            cls.product_id == product_id, cls.location_id == location_id, cls.batch_number == batch_number
        )
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalar(statement.limit(1)) is not None


class Alert(Base, Model, TimestampMixin):
    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("product_id", "location_id", "alert_type", name="uq_alert_product_location_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(15), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    current_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    threshold_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    days_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    product: Mapped[Product] = relationship(lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")

    @classmethod
    def synchronize(cls, db: Session) -> None:
        """Refresh the alert inbox from current quantities, thresholds, batches and expiry dates."""
        locations = Location.ensure_defaults(db)
        products = list(db.scalars(select(Product).where(Product.is_active.is_(True))).all())
        thresholds = StockThreshold.lookup(db)
        batches = StockBatch.live_by_pair(db)
        existing = {
            (item.product_id, item.location_id, item.alert_type): item
            for item in db.scalars(select(cls)).all()
        }
        current_keys: set[tuple[int, int, str]] = set()
        today = date.today()
        now = datetime.now()

        for location in locations:
            quantities = LocationStock.quantity_map(db, location, products)
            for product in products:
                quantity = quantities[product.id]
                custom = thresholds.get((product.id, location.id))
                threshold = custom if custom is not None else product.reorder_level
                basis = "set for this location" if custom is not None else "the reorder level"
                conditions = []
                if quantity <= 0:
                    conditions.append(("OUT_OF_STOCK", "CRITICAL", "Out of stock",
                                       f"{product.name} ({product.sku}) has no stock at {location.name}.",
                                       quantity, threshold, None, None))
                elif quantity <= threshold:
                    conditions.append(("LOW_STOCK", "WARNING", "Low stock",
                                       f"{product.name} ({product.sku}) has {quantity} units at {location.name}; "
                                       f"the minimum here is {threshold} ({basis}).",
                                       quantity, threshold, None, None))

                if quantity > 0 and product.track_expiry:
                    rows = batches.get((product.id, location.id), [])
                    if rows:
                        unbatched = quantity - sum(batch.quantity for batch in rows)
                        if unbatched > 0 and product.expiry_date:
                            rows = rows + [SimpleNamespace(
                                batch_number="(no batch)", quantity=unbatched,
                                expiry_date=product.expiry_date)]
                        conditions.extend(cls._batch_conditions(product, location, quantity, rows, today))
                    elif product.expiry_date:
                        days = (product.expiry_date - today).days
                        if days < 0:
                            conditions.append(("EXPIRED", "CRITICAL", "Product expired",
                                               f"{product.name} ({product.sku}) expired {abs(days)} day(s) ago at {location.name}.",
                                               quantity, None, product.expiry_date, days))
                        elif days <= product.expiry_alert_days:
                            conditions.append(("EXPIRING", "WARNING", "Product expiring soon",
                                               f"{product.name} ({product.sku}) expires in {days} day(s); "
                                               f"{quantity} units are recorded at {location.name}.",
                                               quantity, None, product.expiry_date, days))

                for alert_type, severity, title, message, current_quantity, limit, expiry, days in conditions:
                    key = (product.id, location.id, alert_type)
                    current_keys.add(key)
                    alert = existing.get(key)
                    if alert is None:
                        alert = cls(product_id=product.id, location_id=location.id, alert_type=alert_type)
                        db.add(alert)
                    elif not alert.is_active:
                        # The problem came back: notify again, as a fresh alert.
                        alert.is_read = False
                        alert.created_at = now
                    alert.severity = severity
                    alert.title = title
                    alert.message = message
                    alert.current_quantity = current_quantity
                    alert.threshold_quantity = limit
                    alert.expiry_date = expiry
                    alert.days_remaining = days
                    alert.is_active = True
                    alert.resolved_at = None

        for key, alert in existing.items():
            if alert.is_active and key not in current_keys:
                alert.is_active = False
                alert.resolved_at = now

        try:
            db.commit()
        except IntegrityError:
            # Two requests raised the same new alert at once; the other one won.
            db.rollback()

    @staticmethod
    def _batch_conditions(product: Product, location: Location, on_hand: int,
                          rows: list[StockBatch], today: date) -> list[tuple]:
        """Expired / expiring alerts for the batches of one product at one location.

        Stock is assumed to be sold earliest-expiry first (FEFO), so the units still on
        hand belong to the batches that expire last. Working backwards from the latest
        batch tells us which expiring units are really still on the shelf.
        """
        remaining = on_hand
        expired: list[tuple[StockBatch, int, int]] = []
        expiring: list[tuple[StockBatch, int, int]] = []
        for batch in sorted(rows, key=lambda item: item.expiry_date, reverse=True):
            if remaining <= 0:
                break
            units = min(batch.quantity, remaining)
            remaining -= units
            days = (batch.expiry_date - today).days
            if days < 0:
                expired.append((batch, units, days))
            elif days <= product.expiry_alert_days:
                expiring.append((batch, units, days))

        found = []
        for group, alert_type, severity, title in (
            (expired, "EXPIRED", "CRITICAL", "Batch expired"),
            (expiring, "EXPIRING", "WARNING", "Batch expiring soon"),
        ):
            if not group:
                continue
            group.sort(key=lambda item: item[0].expiry_date)
            first, _, first_days = group[0]
            units = sum(entry[1] for entry in group)
            when = f"expired {abs(first_days)} day(s) ago" if first_days < 0 else (
                "expires today" if first_days == 0 else f"expires in {first_days} day(s)")
            more = f" (+{len(group) - 1} more batch{'es' if len(group) > 2 else ''})" if len(group) > 1 else ""
            message = (f"{product.name} ({product.sku}) batch {first.batch_number}{more} {when} at "
                       f"{location.name}; {units} unit(s) affected.")
            found.append((alert_type, severity, title, message, units, None, first.expiry_date, first_days))
        return found

    @classmethod
    def listing(cls, db: Session, *, alert_type: str | None = None, unread_only: bool = False,
                include_resolved: bool = False) -> list["Alert"]:
        statement = select(cls).order_by(cls.is_active.desc(), cls.is_read.asc(), cls.created_at.desc())
        if not include_resolved:
            statement = statement.where(cls.is_active.is_(True))
        if alert_type:
            statement = statement.where(cls.alert_type == alert_type)
        if unread_only:
            statement = statement.where(cls.is_read.is_(False))
        return list(db.scalars(statement).unique().all())

    @classmethod
    def summary(cls, db: Session) -> dict:
        active = list(db.scalars(select(cls).where(cls.is_active.is_(True))).all())
        return {
            "total": len(active),
            "unread": sum(not item.is_read for item in active),
            "critical": sum(item.severity == "CRITICAL" for item in active),
            "low_stock": sum(item.alert_type == "LOW_STOCK" for item in active),
            "out_of_stock": sum(item.alert_type == "OUT_OF_STOCK" for item in active),
            "expiring": sum(item.alert_type == "EXPIRING" for item in active),
            "expired": sum(item.alert_type == "EXPIRED" for item in active),
        }
