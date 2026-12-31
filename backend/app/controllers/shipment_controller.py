"""Shipment controller - Mehedi Hasan Somoy.

MVC role: Controller. Business rules for Shipment Tracking, Delivery Planning,
the drivers' daily schedule and receiver notifications.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import DRIVER, ForbiddenError
from app.models.fleet import Driver, Vehicle
from app.models.location import SHOP, WAREHOUSE, Location
from app.models.purchase_order import PurchaseOrder
from app.models.shipment import (
    SHIPMENT_STATUSES,
    Shipment,
    ShipmentEvent,
    ShipmentNotification,
    ShipmentPurchaseOrder,
)
from app.models.user import User
from app.schemas.shipment import ShipmentCreate, ShipmentPlan
from app.views.shipment_view import (
    render_locations,
    render_notifications,
    render_po_options,
    render_profile,
    render_shipment,
    render_shipments,
)


# Purchase orders whose goods can still be on their way to the warehouse.
OPEN_ORDER_STATUSES = ("SENT", "PARTIALLY_RECEIVED")


class ShipmentController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Shipment Tracking
    # ------------------------------------------------------------------ #
    def locations(self) -> list[dict]:
        """GET /api/fleet/shipments/locations - warehouses and shops to pick from."""
        return render_locations(Location.ensure_defaults(self.db))

    def purchase_orders(self) -> list[dict]:
        """GET .../shipments/purchase-orders - sent orders whose goods are still on the way."""
        orders = []
        for status in OPEN_ORDER_STATUSES:
            orders += PurchaseOrder.all(self.db, status_filter=status, limit=100)
        orders.sort(key=lambda order: order.id, reverse=True)
        return render_po_options(orders)

    def index(self) -> list[dict]:
        return render_shipments(Shipment.all(self.db))

    def store(self, payload: ShipmentCreate) -> dict:
        """Create a packed shipment. Only supplier -> warehouse and warehouse -> shop exist."""
        order = None
        if payload.purchase_order_id is not None:
            order = PurchaseOrder.find(self.db, payload.purchase_order_id)
            if order is None:
                raise NotFoundError("Purchase order was not found")
            if order.status not in OPEN_ORDER_STATUSES:
                raise ConflictError(
                    f"{order.po_number} is {order.status.replace('_', ' ').lower()}; goods can only "
                    "be shipped for an order that was sent and is not fully received yet."
                )
            if payload.destination_location_id not in (None, order.location_id):
                raise ValidationError("The destination must be the warehouse on the purchase order")
            destination = self._location(order.location_id)
        else:
            destination = self._location(payload.destination_location_id)
        if order is not None:
            if destination.kind != WAREHOUSE:
                raise ValidationError("A supplier shipment must be delivered to a warehouse")
            origin_name = order.supplier_name
            payload.origin_supplier = order.supplier_name[:100]
        elif payload.origin_location_id is not None:
            origin = self._location(payload.origin_location_id)
            if origin.kind != WAREHOUSE or destination.kind != SHOP:
                raise ValidationError("A warehouse shipment must go from a warehouse to a shop")
            origin_name = origin.name
        else:
            if destination.kind != WAREHOUSE:
                raise ValidationError("A supplier shipment must be delivered to a warehouse")
            origin_name = payload.origin_supplier

        number = Shipment.next_number(self.db, Shipment.shipment_number, "SHP")
        shipment = Shipment(
            shipment_number=number,
            origin_location_id=payload.origin_location_id,
            origin_supplier=payload.origin_supplier,
            destination_location_id=destination.id,
            weight_kg=payload.weight_kg,
        )
        if order is not None:
            shipment.po_link = ShipmentPurchaseOrder(
                purchase_order_id=order.id, po_number=order.po_number
            )
        shipment.events.append(ShipmentEvent(status="PACKED"))
        self._notify(
            shipment,
            f"{number} packed at {origin_name} for {destination.name} ({shipment.weight_kg} kg)"
            + (f" - order {order.po_number}" if order else ""),
        )
        return render_shipment(shipment.save(self.db))

    def advance(self, shipment_id: int, user: User) -> dict:
        """Move a shipment to the next step of its timeline and tell the receiver."""
        shipment = self._shipment(shipment_id)
        self._ensure_allowed(shipment, user)
        if shipment.status == "DELIVERED":
            raise ConflictError("Shipment is already delivered")
        if shipment.vehicle is None:
            raise ConflictError("Plan a vehicle before dispatching")

        target = SHIPMENT_STATUSES[SHIPMENT_STATUSES.index(shipment.status) + 1]
        if target == "DISPATCHED" and shipment.delivery_date > date.today():
            raise ConflictError(f"This delivery is planned for {shipment.delivery_date}")

        shipment.events.append(ShipmentEvent(status=target))
        message = (
            f"{shipment.shipment_number} is now {target.replace('_', ' ').lower()}: "
            f"{shipment.origin} -> {shipment.destination}"
        )
        if shipment.po_number:
            message += f" (order {shipment.po_number})"
            if target == "DELIVERED":
                message += f". Record the goods receipt on {shipment.po_number}."
        self._notify(shipment, message)
        shipment.update(self.db, {"status": target})

        # Keep the fleet status in step with what is on the road.
        if shipment.vehicle.status != "MAINTENANCE":
            busy = Shipment.on_road(self.db, shipment.vehicle_id)
            shipment.vehicle.update(self.db, {"status": "IN_TRANSIT" if busy else "AVAILABLE"})
        return render_shipment(shipment)

    def destroy(self, shipment_id: int) -> None:
        shipment = self._shipment(shipment_id)
        if shipment.status != "PACKED":
            raise ConflictError("Only a packed shipment can be deleted")
        shipment.delete(self.db)

    # ------------------------------------------------------------------ #
    # Delivery Planning
    # ------------------------------------------------------------------ #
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
                other.driver_id != driver.id or other.origin_key != shipment.origin_key
            ):
                raise ConflictError(f"Vehicle is already booked ({other.shipment_number})")
            if not same_vehicle and other.driver_id == driver.id:
                raise ConflictError(f"Driver is already booked ({other.shipment_number})")
        if load > vehicle.capacity_kg:
            raise ConflictError(f"Overloaded: {load} kg exceeds {vehicle.capacity_kg} kg")

        data = {"vehicle_id": vehicle.id, "driver_id": driver.id, "delivery_date": day}
        return render_shipment(shipment.update(self.db, data))

    def schedule(self, driver_id: int, day: date | None) -> list[dict]:
        """A driver's shipments for one date (a manager looks up any driver)."""
        if Driver.find(self.db, driver_id) is None:
            raise NotFoundError(f"Driver #{driver_id} was not found")
        return render_shipments(Shipment.for_driver(self.db, driver_id, day or date.today()))

    def my_schedule(self, user: User, day: date | None) -> list[dict]:
        """The signed-in driver's own shipments for one date."""
        driver = Driver.for_user(self.db, user.id)
        if driver is None:
            raise NotFoundError("No driver profile is linked to your account. Ask a manager.")
        return self.schedule(driver.id, day)

    def my_profile(self, user: User) -> dict:
        """GET /api/fleet/shipments/my-profile - the signed-in driver's own page."""
        driver = Driver.for_user(self.db, user.id)
        if driver is None:
            raise NotFoundError("No driver profile is linked to your account. Ask a manager.")
        return render_profile(
            driver,
            Driver.assigned_vehicle(self.db, driver.id),
            user.email,
            Shipment.for_driver(self.db, driver.id, date.today()),
            Shipment.open_for_driver(self.db, driver.id),
        )

    # ------------------------------------------------------------------ #
    # Receiver notifications
    # ------------------------------------------------------------------ #
    def notifications(self) -> list[dict]:
        return render_notifications(ShipmentNotification.listing(self.db))

    def mark_read(self, notification_id: int) -> dict:
        item = ShipmentNotification.find(self.db, notification_id)
        if item is None:
            raise NotFoundError(f"Notification #{notification_id} was not found")
        item.update(self.db, {"is_read": True})
        return render_notifications([item])[0]

    def mark_all_read(self, location_id: int | None) -> dict:
        items = ShipmentNotification.unread(self.db, location_id)
        for item in items:
            item.is_read = True
        self.db.commit()
        return {"marked": len(items)}

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _shipment(self, shipment_id: int) -> Shipment:
        shipment = Shipment.find(self.db, shipment_id)
        if shipment is None:
            raise NotFoundError(f"Shipment #{shipment_id} was not found")
        return shipment

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found")
        return location

    def _ensure_allowed(self, shipment: Shipment, user: User) -> None:
        """A driver may only update the shipments planned for them."""
        if (user.role or "").upper() != DRIVER:
            return
        driver = Driver.for_user(self.db, user.id)
        if driver is None or driver.id != shipment.driver_id:
            raise ForbiddenError("This shipment is not assigned to you.")

    def _notify(self, shipment: Shipment, message: str) -> None:
        shipment.notifications.append(
            ShipmentNotification(location_id=shipment.destination_location_id, message=message)
        )
