"""Shipment models - owned by Mehedi Hasan Somoy.

MVC role: Model. Columns and queries for shipments, their status timeline and
the notifications sent to the receiving location.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.fleet import Driver, Vehicle
from app.models.location import Location
from app.models.purchase_order import PurchaseOrder  # noqa: F401 (registers the FK target table)

# Order matters: a shipment moves one step at a time, left to right.
SHIPMENT_STATUSES = ("PACKED", "DISPATCHED", "IN_TRANSIT", "DELIVERED")


class Shipment(Base, Model, TimestampMixin):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    # Warehouse -> shop uses origin_location_id. Supplier -> warehouse uses origin_supplier
    # (free text until the Supplier module exists). Exactly one of the two is set.
    origin_location_id: Mapped[int | None] = mapped_column(ForeignKey("locations.id"))
    origin_supplier: Mapped[str | None] = mapped_column(String(100))
    destination_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id"), nullable=False
    )
    weight_kg: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PACKED")
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"))
    delivery_date: Mapped[date | None] = mapped_column(Date)

    origin_location: Mapped[Location | None] = relationship(
        foreign_keys=[origin_location_id], lazy="joined"
    )
    destination_location: Mapped[Location] = relationship(
        foreign_keys=[destination_location_id], lazy="joined"
    )
    vehicle: Mapped[Vehicle | None] = relationship(lazy="joined")
    driver: Mapped[Driver | None] = relationship(lazy="joined")
    events: Mapped[list["ShipmentEvent"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ShipmentEvent.id"
    )
    notifications: Mapped[list["ShipmentNotification"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", lazy="select"
    )
    # A supplier -> warehouse delivery that carries a purchase order's goods.
    po_link: Mapped["ShipmentPurchaseOrder | None"] = relationship(
        back_populates="shipment", cascade="all, delete-orphan", uselist=False, lazy="joined"
    )

    @property
    def purchase_order_id(self) -> int | None:
        return self.po_link.purchase_order_id if self.po_link else None

    @property
    def po_number(self) -> str | None:
        return self.po_link.po_number if self.po_link else None

    @property
    def origin(self) -> str:
        return self.origin_location.name if self.origin_location else (self.origin_supplier or "")

    @property
    def destination(self) -> str:
        return self.destination_location.name

    @property
    def origin_key(self) -> tuple:
        """Two shipments share a trip only when they start from the same place."""
        return (self.origin_location_id, (self.origin_supplier or "").lower())

    @property
    def plate_number(self) -> str | None:
        return self.vehicle.plate_number if self.vehicle else None

    @property
    def driver_name(self) -> str | None:
        return self.driver.full_name if self.driver else None

    @classmethod
    def all(cls, db: Session) -> list["Shipment"]:
        """SELECT shipments, newest first."""
        return list(db.scalars(select(cls).order_by(cls.id.desc())).all())

    @classmethod
    def booked_on(cls, db: Session, day: date, exclude_id: int) -> list["Shipment"]:
        """SELECT the other shipments planned for one date."""
        statement = select(cls).where(cls.delivery_date == day, cls.id != exclude_id)
        return list(db.scalars(statement).all())

    @classmethod
    def for_driver(cls, db: Session, driver_id: int, day: date) -> list["Shipment"]:
        """SELECT one driver's shipments for one date (the daily schedule)."""
        statement = select(cls).where(cls.driver_id == driver_id, cls.delivery_date == day)
        return list(db.scalars(statement.order_by(cls.id)).all())

    @classmethod
    def open_for_driver(cls, db: Session, driver_id: int) -> list["Shipment"]:
        """SELECT a driver's planned shipments that are not delivered yet, soonest first."""
        statement = select(cls).where(cls.driver_id == driver_id, cls.status != "DELIVERED")
        return list(db.scalars(statement.order_by(cls.delivery_date, cls.id)).all())

    @classmethod
    def on_road(cls, db: Session, vehicle_id: int) -> int:
        """SELECT COUNT of this vehicle's dispatched, undelivered shipments."""
        return cls.count_where(
            db, cls.vehicle_id == vehicle_id, cls.status.in_(("DISPATCHED", "IN_TRANSIT"))
        )


class ShipmentPurchaseOrder(Base):
    """Which purchase order a supplier shipment is delivering (one row per such shipment).

    A separate small table, so the shared `shipments` table needs no new column.
    """

    __tablename__ = "shipment_purchase_orders"

    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"), primary_key=True
    )
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    po_number: Mapped[str] = mapped_column(String(20), nullable=False)

    shipment: Mapped[Shipment] = relationship(back_populates="po_link")


class ShipmentEvent(Base):
    __tablename__ = "shipment_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ShipmentNotification(Base, Model):
    """A message for the location that is receiving a shipment."""

    __tablename__ = "shipment_notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), nullable=False, index=True)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    shipment: Mapped[Shipment] = relationship(back_populates="notifications", lazy="joined")
    location: Mapped[Location] = relationship(lazy="joined")

    @property
    def shipment_number(self) -> str:
        return self.shipment.shipment_number

    @property
    def location_name(self) -> str:
        return self.location.name

    @classmethod
    def listing(cls, db: Session, *, limit: int = 100) -> list["ShipmentNotification"]:
        """SELECT the newest notifications first."""
        statement = select(cls).order_by(cls.id.desc()).limit(limit)
        return list(db.scalars(statement).unique().all())

    @classmethod
    def unread(cls, db: Session, location_id: int | None = None) -> list["ShipmentNotification"]:
        """SELECT unread notifications, optionally for one receiving location."""
        statement = select(cls).where(cls.is_read.is_(False))
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        return list(db.scalars(statement).unique().all())
