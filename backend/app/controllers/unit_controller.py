"""Unit controller.

MVC role: Controller. Owned by Tadline Kabir - "Category, Brand & Unit Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Unit
from app.models.product import Product
from app.schemas.catalog import UnitCreate, UnitUpdate
from app.views.catalog_view import render_unit, render_units


class UnitController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self) -> list[dict]:
        """GET /api/catalog/units."""
        return render_units(Unit.all(self.db))

    def store(self, payload: UnitCreate) -> dict:
        """POST /api/catalog/units."""
        data = payload.model_dump()
        self._ensure_name(data["name"])
        self._ensure_symbol(data["symbol"])
        return render_unit(Unit(**data).save(self.db))

    def update(self, unit_id: int, payload: UnitUpdate) -> dict:
        """PATCH /api/catalog/units/{id}."""
        unit = self._unit(unit_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("name"):
            self._ensure_name(data["name"], exclude_id=unit.id)
        if data.get("symbol"):
            self._ensure_symbol(data["symbol"], exclude_id=unit.id)
        return render_unit(unit.update(self.db, data))

    def destroy(self, unit_id: int) -> None:
        """DELETE /api/catalog/units/{id}."""
        unit = self._unit(unit_id)
        used_by = Product.count_where(self.db, Product.unit_id == unit.id)
        if used_by:
            raise ConflictError(
                f"Unit is used by {used_by} product(s). Reassign them first."
            )
        unit.delete(self.db)

    def _unit(self, unit_id: int) -> Unit:
        unit = Unit.find(self.db, unit_id)
        if unit is None:
            raise NotFoundError(f"Unit #{unit_id} was not found")
        return unit

    def _ensure_name(self, name: str, exclude_id: int | None = None) -> None:
        if Unit.name_exists(self.db, name, exclude_id=exclude_id):
            raise ConflictError(f"Unit name '{name}' already exists")

    def _ensure_symbol(self, symbol: str, exclude_id: int | None = None) -> None:
        if Unit.symbol_exists(self.db, symbol, exclude_id=exclude_id):
            raise ConflictError(f"Unit symbol '{symbol}' already exists")

