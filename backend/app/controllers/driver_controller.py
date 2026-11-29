"""Driver controller.

MVC role: Controller. Owned by Mehedi Hasan Somoy - "Vehicle & Driver Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.fleet import Driver
from app.schemas.fleet import DriverCreate, DriverUpdate
from app.views.fleet_view import render_driver, render_drivers

UNASSIGNABLE_STATUSES = ("ON_LEAVE", "INACTIVE")


class DriverController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(
        self, *, search: str | None = None, status_filter: str | None = None
    ) -> list[dict]:
        """GET /api/fleet/drivers."""
        return render_drivers(
            Driver.all(self.db, search=search, status_filter=status_filter)
        )

    def store(self, payload: DriverCreate) -> dict:
        """POST /api/fleet/drivers."""
        data = payload.model_dump()
        if Driver.license_exists(self.db, data["license_number"]):
            raise ConflictError(
                f"License '{data['license_number']}' is already registered"
            )
        return render_driver(Driver(**data).save(self.db))

    def update(self, driver_id: int, payload: DriverUpdate) -> dict:
        """PATCH /api/fleet/drivers/{id}."""
        driver = self._driver(driver_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("license_number") and Driver.license_exists(
            self.db, data["license_number"], exclude_id=driver.id
        ):
            raise ConflictError(
                f"License '{data['license_number']}' is already registered"
            )
        if data.get("status") in UNASSIGNABLE_STATUSES:
            vehicle = Driver.assigned_vehicle(self.db, driver.id)
            if vehicle is not None:
                raise ConflictError(
                    f"Driver is assigned to vehicle {vehicle.plate_number}. "
                    "Unassign the driver before changing the status."
                )
        return render_driver(driver.update(self.db, data))

    def destroy(self, driver_id: int) -> None:
        """DELETE /api/fleet/drivers/{id}."""
        driver = self._driver(driver_id)
        vehicle = Driver.assigned_vehicle(self.db, driver.id)
        if vehicle is not None:
            raise ConflictError(
                f"Driver is assigned to vehicle {vehicle.plate_number}. Unassign first."
            )
        driver.delete(self.db)

    def _driver(self, driver_id: int) -> Driver:
        driver = Driver.find(self.db, driver_id)
        if driver is None:
            raise NotFoundError(f"Driver #{driver_id} was not found")
        return driver
