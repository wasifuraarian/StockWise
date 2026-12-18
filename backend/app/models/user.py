"""User model - sign-in accounts.
MVC role: Model. Owns the SQL that reads and writes the users table.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database.base import Base
from app.models.base import Model, TimestampMixin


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

    @classmethod
    def find_by_email(cls, db: Session, email: str) -> "User | None":
        """SELECT one account by its (lower-cased) email address."""
        return db.scalars(select(cls).where(cls.email == email)).first()

    def record_login(self, db: Session) -> "User":
        """UPDATE last_login_at to now."""
        return self.update(db, {"last_login_at": datetime.now()})
