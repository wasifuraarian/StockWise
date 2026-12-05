"""Category, Brand and Unit models - owned by Tadline Kabir.

MVC role: Model. Each class owns the SQL that reads and writes its table.
"""

from sqlalchemy import String, Text, select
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

