"""Shared model helpers.

MVC role: Model infrastructure.

A model owns the data logic of its own table: it knows the SQL used to read and
write its rows (SELECT / INSERT / UPDATE / DELETE). Controllers never build
queries themselves - they ask a model.
"""

from datetime import date, datetime

from sqlalchemy import DateTime, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column


class TimestampMixin:
    """Adds created_at / updated_at columns to a model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Model:
    """Data-access behaviour shared by every table model.

    This is the traditional MVC model: one class per table that holds both the
    columns and the SQL that reads or writes them. Business rules stay in the
    controller.
    """

    @classmethod
    def find(cls, db: Session, record_id: int):
        """SELECT one row by primary key. Returns None when it does not exist."""
        return db.get(cls, record_id)

    @classmethod
    def count_all(cls, db: Session) -> int:
        """SELECT COUNT(*) over the whole table."""
        return db.scalar(select(func.count()).select_from(cls)) or 0

    @classmethod
    def count_where(cls, db: Session, *conditions) -> int:
        """SELECT COUNT(*) ... WHERE <conditions>."""
        statement = select(func.count()).select_from(cls).where(*conditions)
        return db.scalar(statement) or 0

    def save(self, db: Session):
        """INSERT a new row or UPDATE this one, then reload it from the database."""
        db.add(self)
        db.commit()
        db.refresh(self)
        return self

    def update(self, db: Session, data: dict):
        """UPDATE the columns listed in data."""
        for field, value in data.items():
            setattr(self, field, value)
        return self.save(db)

    def delete(self, db: Session) -> None:
        """DELETE this row."""
        db.delete(self)
        db.commit()

    @classmethod
    def next_number(cls, db: Session, column, prefix: str) -> str:
        """SELECT the highest number so far and build the next document number."""
        stem = f"{prefix}-{date.today().year}-"
        last = db.scalar(
            select(column).where(column.like(f"{stem}%")).order_by(column.desc()).limit(1)
        )
        sequence = int(last.rsplit("-", 1)[1]) + 1 if last else 1
        return f"{stem}{sequence:04d}"
