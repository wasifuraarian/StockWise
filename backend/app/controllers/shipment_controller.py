"""Shipment controller - Mehedi Hasan Somoy.

MVC role: Controller. Business rules for Shipment Tracking and Delivery Planning.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.fleet import Vehicle
from app.models.shipment import SHIPMENT_STATUSES, Shipment, ShipmentEvent
from app.schemas.shipment import ShipmentCreate, ShipmentPlan
from app.views.shipment_view import render_shipment, render_shipments


class ShipmentController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self) -> list[dict]:
        return render_shipments(Shipment.all(self.db))

    def store(self, payload: ShipmentCreate) -> dict:
        number = Shipment.next_number(self.db, Shipment.shipment_number, "SHP")
        shipment = Shipment(shipment_number=number, **payload.model_dump())
        shipment.events.append(ShipmentEvent(status="PACKED"))
        return render_shipment(shipment.save(self.db))

    def plan(self, shipment_id: int, payload: ShipmentPlan) -> dict:
        """Book a vehicle and its driver for a date."""
        shipment = self._shipment(shipment_id)
        day = payload.delivery_date
        if shipment.status != "PACKED":
            raise ConflictError("Only a packed shipment can be planned")
        if day < date.today():
            raise ValidationError("Delivery date cannot be in the past")

        vehicle = Vehicle.find(self.db, payload.vehicle_id)
        if vehicle is None:
            raise NotFoundError("Vehicle was not found")
        if vehicle.status == "MAINTENANCE":
            raise ConflictError("Vehicle is under maintenance")
        driver = vehicle.driver
        if driver is None or driver.status != "ACTIVE":
            raise ConflictError("Vehicle needs an active driver")
        if driver.license_expiry and driver.license_expiry < day:
            raise ConflictError("Driver's licence expires before that date")

        load = shipment.weight_kg
        for other in Shipment.booked_on(self.db, day, exclude_id=shipment.id):
            same_vehicle = other.vehicle_id == vehicle.id
            if same_vehicle:
                load += other.weight_kg
            # One vehicle + driver makes one trip per day, from one origin.
            if same_vehicle and (
                other.driver_id != driver.id
                or other.origin.lower() != shipment.origin.lower()
            ):
                raise ConflictError(f"Vehicle is already booked ({other.shipment_number})")
            if not same_vehicle and other.driver_id == driver.id:
                raise ConflictError(f"Driver is already booked ({other.shipment_number})")
        if load > vehicle.capacity_kg:
            raise ConflictError(f"Overloaded: {load} kg exceeds {vehicle.capacity_kg} kg")

        data = {"vehicle_id": vehicle.id, "driver_id": driver.id, "delivery_date": day}
        return render_shipment(shipment.update(self.db, data))

    def advance(self, shipment_id: int) -> dict:
        """Move a shipment to the next step of its timeline."""
        shipment = self._shipment(shipment_id)
        if shipment.status == "DELIVERED":
            raise ConflictError("Shipment is already delivered")
        if shipment.vehicle is None:
            raise ConflictError("Plan a vehicle before dispatching")

        target = SHIPMENT_STATUSES[SHIPMENT_STATUSES.index(shipment.status) + 1]
        shipment.events.append(ShipmentEvent(status=target))
        shipment.update(self.db, {"status": target})

        # Keep the fleet status in step with what is on the road.
        busy = Shipment.on_road(self.db, shipment.vehicle_id)
        shipment.vehicle.update(self.db, {"status": "IN_TRANSIT" if busy else "AVAILABLE"})
        return render_shipment(shipment)

    def destroy(self, shipment_id: int) -> None:
        shipment = self._shipment(shipment_id)
        if shipment.status != "PACKED":
            raise ConflictError("Only a packed shipment can be deleted")
        shipment.delete(self.db)

    def _shipment(self, shipment_id: int) -> Shipment:
        shipment = Shipment.find(self.db, shipment_id)
        if shipment is None:
            raise NotFoundError(f"Shipment #{shipment_id} was not found")
        return shipment
