"""Persisted low-stock and expiry alerts (MVC Model)."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.product import Product
from app.models.location import Location, LocationStock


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
        """Refresh the alert inbox from current product quantities and expiry dates."""
        locations = Location.ensure_defaults(db)
        products = list(db.scalars(select(Product).where(Product.is_active.is_(True))).all())
        existing = {
            (item.product_id, item.location_id, item.alert_type): item
            for item in db.scalars(select(cls)).all()
        }
        current_keys: set[tuple[int, int, str]] = set()
        today = date.today()

        for product in products:
            for location in locations:
                quantity = LocationStock.quantity_at(db, product, location)
                conditions = []
                if quantity <= 0:
                    conditions.append(("OUT_OF_STOCK", "CRITICAL", "Out of stock",
                                       f"{product.name} ({product.sku}) has no stock at {location.name}.",
                                       quantity, product.reorder_level, None, None))
                elif quantity <= product.reorder_level:
                    conditions.append(("LOW_STOCK", "WARNING", "Low stock",
                                       f"{product.name} ({product.sku}) has {quantity} units at {location.name}; reorder level is {product.reorder_level}.",
                                       quantity, product.reorder_level, None, None))

                if quantity > 0 and product.track_expiry and product.expiry_date:
                    days = (product.expiry_date - today).days
                    if days < 0:
                        conditions.append(("EXPIRED", "CRITICAL", "Product expired",
                                           f"{product.name} ({product.sku}) expired {abs(days)} day(s) ago at {location.name}.",
                                           quantity, product.reorder_level, product.expiry_date, days))
                    elif days <= product.expiry_alert_days:
                        conditions.append(("EXPIRING", "WARNING", "Product expiring soon",
                                           f"{product.name} ({product.sku}) expires in {days} day(s); {quantity} units are recorded at {location.name}.",
                                           quantity, product.reorder_level, product.expiry_date, days))

                for alert_type, severity, title, message, current_quantity, threshold, expiry, days in conditions:
                    key = (product.id, location.id, alert_type)
                    current_keys.add(key)
                    alert = existing.get(key)
                    if alert is None:
                        alert = cls(product_id=product.id, location_id=location.id, alert_type=alert_type)
                        db.add(alert)
                    elif not alert.is_active:
                        alert.is_read = False
                    alert.severity = severity
                    alert.title = title
                    alert.message = message
                    alert.current_quantity = current_quantity
                    alert.threshold_quantity = threshold
                    alert.expiry_date = expiry
                    alert.days_remaining = days
                    alert.is_active = True
                    alert.resolved_at = None

        for key, alert in existing.items():
            if alert.is_active and key not in current_keys:
                alert.is_active = False
                alert.resolved_at = datetime.now()

        db.commit()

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
            "low_stock": sum(item.alert_type == "LOW_STOCK" for item in active),
            "out_of_stock": sum(item.alert_type == "OUT_OF_STOCK" for item in active),
            "expiring": sum(item.alert_type == "EXPIRING" for item in active),
            "expired": sum(item.alert_type == "EXPIRED" for item in active),
        }
