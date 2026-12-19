"""Vehicle controller.

MVC role: Controller. Owned by Mehedi Hasan Somoy - "Vehicle & Driver Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.fleet import Driver, Vehicle
from app.schemas.fleet import AssignDriver, VehicleCreate, VehicleUpdate
from app.views.fleet_view import render_vehicle, render_vehicles


class VehicleController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, *, status_filter: str | None = None) -> list[dict]:
        """GET /api/fleet/vehicles."""
        return render_vehicles(Vehicle.all(self.db, status_filter=status_filter))

    def store(self, payload: VehicleCreate) -> dict:
        """POST /api/fleet/vehicles."""
        data = payload.model_dump()
        if Vehicle.plate_exists(self.db, data["plate_number"]):
            raise ConflictError(f"Vehicle {data['plate_number']} already exists")
        if data.get("driver_id") is not None:
            self._ensure_available_driver(data["driver_id"])
        return render_vehicle(Vehicle(**data).save(self.db))

    def update(self, vehicle_id: int, payload: VehicleUpdate) -> dict:
        """PATCH /api/fleet/vehicles/{id}."""
        vehicle = self._vehicle(vehicle_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("plate_number") and Vehicle.plate_exists(
            self.db, data["plate_number"], exclude_id=vehicle.id
        ):
            raise ConflictError(f"Vehicle {data['plate_number']} already exists")
        return render_vehicle(vehicle.update(self.db, data))

    def assign_driver(self, vehicle_id: int, payload: AssignDriver) -> dict:
        """PATCH /api/fleet/vehicles/{id}/driver - assign or clear the driver."""
        vehicle = self._vehicle(vehicle_id)
        if payload.driver_id is not None:
            self._ensure_available_driver(
                payload.driver_id, vehicle_id=vehicle.id, move=payload.move
            )
        return render_vehicle(vehicle.update(self.db, {"driver_id": payload.driver_id}))

    def destroy(self, vehicle_id: int) -> None:
        """DELETE /api/fleet/vehicles/{id}."""
        self._vehicle(vehicle_id).delete(self.db)

    # ------------------------------------------------------------------ #
    # Business rules / request helpers
    # ------------------------------------------------------------------ #
    def _vehicle(self, vehicle_id: int) -> Vehicle:
        vehicle = Vehicle.find(self.db, vehicle_id)
        if vehicle is None:
            raise NotFoundError(f"Vehicle #{vehicle_id} was not found")
        return vehicle

    def _ensure_available_driver(
        self, driver_id: int, vehicle_id: int | None = None, move: bool = False
    ) -> Driver:
        """A driver drives one vehicle at a time and only while ACTIVE.

        With move=True a driver already on another vehicle is taken off it first.
        """
        driver = Driver.find(self.db, driver_id)
        if driver is None:
            raise NotFoundError(f"Driver #{driver_id} was not found")
        if driver.status != "ACTIVE":
            raise ConflictError(
                f"Driver '{driver.full_name}' is {driver.status.lower()} and cannot be assigned"
            )
        other = Vehicle.assigned_to_driver(self.db, driver.id, exclude_id=vehicle_id)
        if other is not None and move:
            other.update(self.db, {"driver_id": None})
        elif other is not None:
            raise ConflictError(
                f"Driver '{driver.full_name}' is already assigned to vehicle {other.plate_number}"
            )
        return driver
