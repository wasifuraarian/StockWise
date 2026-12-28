"""User model - sign-in accounts.
MVC role: Model. Owns the SQL that reads and writes the users table.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.base import Base
from app.models.base import Model, TimestampMixin
from app.models.location import Location


class User(Base, Model, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # OWNER | WAREHOUSE_MANAGER | SHOP_MANAGER | CASHIER (see app/core/permissions.py)
    role: Mapped[str] = mapped_column(
        String(30), nullable=False, default="CASHIER", server_default="CASHIER"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Shop & Staff Management: the branch (or warehouse) this person works at.
    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)

    location: Mapped[Location | None] = relationship(lazy="joined")

    @property
    def location_name(self) -> str | None:
        return self.location.name if self.location else None

    @classmethod
    def find_by_email(cls, db: Session, email: str) -> "User | None":
        """SELECT one account by its (lower-cased) email address."""
        return db.scalars(select(cls).where(cls.email == email)).first()

    def record_login(self, db: Session) -> "User":
        """UPDATE last_login_at to now."""
        return self.update(db, {"last_login_at": datetime.now()})

    @classmethod
    def staff_listing(
        cls,
        db: Session,
        *,
        roles: tuple[str, ...],
        search: str | None = None,
        role: str | None = None,
        location_id: int | None = None,
        active: bool | None = None,
    ) -> list["User"]:
        """SELECT staff accounts (only the given roles), filtered and sorted by name."""
        statement = select(cls).where(cls.role.in_(roles)).order_by(cls.full_name, cls.id)
        if role:
            statement = statement.where(cls.role == role)
        if location_id is not None:
            statement = statement.where(cls.location_id == location_id)
        if active is not None:
            statement = statement.where(cls.is_active.is_(active))
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(cls.full_name.like(pattern), cls.email.like(pattern), cls.phone.like(pattern))
            )
        return list(db.scalars(statement).unique().all())

    @classmethod
    def count_active_with_role(cls, db: Session, role: str) -> int:
        """COUNT the active accounts that hold one role."""
        return cls.count_where(db, cls.role == role, cls.is_active.is_(True))

    @classmethod
    def count_active_at(cls, db: Session, location_id: int) -> int:
        """COUNT the active accounts assigned to one location."""
        return cls.count_where(db, cls.location_id == location_id, cls.is_active.is_(True))

    @classmethod
    def counts_by_location(cls, db: Session) -> dict[int, int]:
        """location id -> number of active staff assigned there."""
        rows = db.execute(
            select(cls.location_id, func.count(cls.id))
            .where(cls.location_id.is_not(None), cls.is_active.is_(True))
            .group_by(cls.location_id)
        ).all()
        return {location_id: int(total) for location_id, total in rows}
