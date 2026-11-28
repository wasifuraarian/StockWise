"""Declarative base shared by every ORM entity (MVC: Model infrastructure)."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base shared by every model of the project."""
