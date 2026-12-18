"""Vehicle & Driver models - owned by Mehedi Hasan Somoy.

MVC role: Model. Each class holds its columns and the SQL for its table.
"""

from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.user import User

DRIVER_STATUSES = ("ACTIVE", "ON_LEAVE", "INACTIVE")
VEHICLE_STATUSES = ("AVAILABLE", "IN_TRANSIT", "MAINTENANCE")


class Driver(Base, Model, TimestampMixin):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    license_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    license_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    # The DRIVER sign-in account this profile belongs to (one account per driver).
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )

    vehicle: Mapped["Vehicle | None"] = relationship(back_populates="driver")

    @classmethod
    def for_user(cls, db: Session, user_id: int) -> "Driver | None":
        """SELECT the driver profile linked to a sign-in account."""
        return db.scalars(select(cls).where(cls.user_id == user_id)).first()

    @classmethod
    def driver_accounts(cls, db: Session) -> list[User]:
        """SELECT the active sign-in accounts that have the DRIVER role."""
        statement = select(User).where(User.role == "DRIVER", User.is_active.is_(True))
        return list(db.scalars(statement.order_by(User.full_name)).all())

    @classmethod
    def all(
        cls,
        db: Session,
        *,
        search: str | None = None,
        status_filter: str | None = None,
    ) -> list["Driver"]:
        """SELECT drivers ordered by name, filtered by search text and status."""
        statement = select(cls).order_by(cls.full_name)
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(cls.full_name.like(pattern), cls.license_number.like(pattern))
            )
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        return list(db.scalars(statement).all())

    @classmethod
    def license_exists(
        cls, db: Session, license_number: str, exclude_id: int | None = None
    ) -> bool:
        """SELECT 1 if another driver already uses this licence number."""
        statement = select(cls.id).where(cls.license_number == license_number)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalar(statement) is not None

    @classmethod
    def assigned_vehicle(cls, db: Session, driver_id: int) -> "Vehicle | None":
        """SELECT the vehicle currently assigned to this driver."""
        return db.scalars(select(Vehicle).where(Vehicle.driver_id == driver_id)).first()


class Vehicle(Base, Model, TimestampMixin):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    plate_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    capacity_kg: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="AVAILABLE")
    driver_id: Mapped[int | None] = mapped_column(
        ForeignKey("drivers.id"), nullable=True
    )

    driver: Mapped[Driver | None] = relationship(
        back_populates="vehicle", lazy="joined"
    )

    @property
    def driver_name(self) -> str | None:
        return self.driver.full_name if self.driver else None

    @classmethod
    def all(cls, db: Session, status_filter: str | None = None) -> list["Vehicle"]:
        """SELECT vehicles ordered by plate number, optionally by status."""
        statement = select(cls).order_by(cls.plate_number)
        if status_filter:
            statement = statement.where(cls.status == status_filter.upper())
        return list(db.scalars(statement).all())

    @classmethod
    def plate_exists(
        cls, db: Session, plate_number: str, exclude_id: int | None = None
    ) -> bool:
        """SELECT 1 if another vehicle already uses this plate number."""
        statement = select(cls.id).where(cls.plate_number == plate_number)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalar(statement) is not None

    @classmethod
    def assigned_to_driver(
        cls, db: Session, driver_id: int, exclude_id: int | None = None
    ) -> "Vehicle | None":
        """SELECT a vehicle this driver is already assigned to."""
        statement = select(cls).where(cls.driver_id == driver_id)
        if exclude_id is not None:
            statement = statement.where(cls.id != exclude_id)
        return db.scalars(statement).first()
