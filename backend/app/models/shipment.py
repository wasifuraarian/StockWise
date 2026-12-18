"""Shipment models - owned by Mehedi Hasan Somoy.

MVC role: Model. Columns and queries for shipments and their status timeline.
"""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.fleet import Driver, Vehicle

# Order matters: a shipment moves one step at a time, left to right.
SHIPMENT_STATUSES = ("PACKED", "DISPATCHED", "IN_TRANSIT", "DELIVERED")


class Shipment(Base, Model, TimestampMixin):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    origin: Mapped[str] = mapped_column(String(100), nullable=False)
    destination: Mapped[str] = mapped_column(String(100), nullable=False)
    weight_kg: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PACKED")
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"))
    delivery_date: Mapped[date | None] = mapped_column(Date)

    vehicle: Mapped[Vehicle | None] = relationship(lazy="joined")
    driver: Mapped[Driver | None] = relationship(lazy="joined")
    events: Mapped[list["ShipmentEvent"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ShipmentEvent.id"
    )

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
    def on_road(cls, db: Session, vehicle_id: int) -> int:
        """SELECT COUNT of this vehicle's dispatched, undelivered shipments."""
        return cls.count_where(
            db, cls.vehicle_id == vehicle_id, cls.status.in_(("DISPATCHED", "IN_TRANSIT"))
        )


class ShipmentEvent(Base):
    __tablename__ = "shipment_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
