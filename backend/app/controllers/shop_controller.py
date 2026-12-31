"""Shop & Staff Management controller - branches (Feature 5).

MVC role: Controller. Creates and edits shop branches (and extra warehouses).
A branch that still holds stock or has active staff cannot be switched off, so
nothing is ever stranded in a place nobody can see.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.location import Location, LocationStock
from app.models.transfer import OPEN_TRANSFER_STATUSES, StockTransfer
from app.models.user import User
from app.schemas.staff import ShopCreate, ShopUpdate
from app.views.staff_view import render_shop


class ShopController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self) -> list[dict]:
        Location.ensure_defaults(self.db)
        staff_counts = User.counts_by_location(self.db)
        return [
            self._render(loc, staff_counts)
            for loc in Location.all(self.db, include_inactive=True)
        ]

    def store(self, payload: ShopCreate) -> dict:
        self._ensure_name_free(payload.name)
        location = Location(
            name=payload.name,
            kind=payload.kind,
            is_primary=False,
            is_active=True,
            address=payload.address,
            phone=payload.phone,
        ).save(self.db)
        return self._render(location)

    def update(self, location_id: int, payload: ShopUpdate) -> dict:
        location = self._location(location_id)
        changes = payload.model_dump(exclude_unset=True)
        if changes.get("name") is None:
            changes.pop("name", None)
        else:
            self._ensure_name_free(changes["name"], except_id=location.id)
        for key in ("address", "phone"):
            if key in changes:
                changes[key] = changes[key] or None
        if changes.get("is_active") is None:
            changes.pop("is_active", None)

        if changes.get("is_active") is False and location.is_active:
            if location.is_primary:
                raise ConflictError("The main warehouse cannot be deactivated.")
            if any(location_id == location.id for _, location_id in StockTransfer.incoming_units(self.db)) or (
                StockTransfer.count_where(
                    self.db,
                    StockTransfer.source_location_id == location.id,
                    StockTransfer.status.in_(OPEN_TRANSFER_STATUSES),
                )
            ):
                raise ConflictError(
                    f"{location.name} has a transfer that is still open. Finish or cancel it first."
                )
            units = LocationStock.total_units(self.db, location)
            if units > 0:
                raise ConflictError(
                    f"{location.name} still holds {units} unit(s) of stock. "
                    "Transfer it to another location first."
                )
            staff = User.count_active_at(self.db, location.id)
            if staff > 0:
                raise ConflictError(
                    f"{staff} active staff member(s) are assigned to {location.name}. "
                    "Move them to another branch first."
                )
        return self._render(location.update(self.db, changes))

    # ------------------------------------------------------------------ #
    def _render(self, location: Location, staff_counts: dict[int, int] | None = None) -> dict:
        staff = (
            staff_counts.get(location.id, 0)
            if staff_counts is not None
            else User.count_active_at(self.db, location.id)
        )
        return render_shop(
            location,
            staff_count=staff,
            units_in_stock=LocationStock.total_units(self.db, location),
        )

    def _location(self, location_id: int) -> Location:
        location = Location.find(self.db, location_id)
        if location is None:
            raise NotFoundError(f"Location #{location_id} was not found.")
        return location

    def _ensure_name_free(self, name: str, except_id: int | None = None) -> None:
        existing = Location.find_by_name(self.db, name)
        if existing is not None and existing.id != except_id:
            raise ConflictError(f"A location called '{existing.name}' already exists.")
