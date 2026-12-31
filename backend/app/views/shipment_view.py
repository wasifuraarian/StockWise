"""Shipment view - Mehedi Hasan Somoy. MVC role: View."""

from app.models.shipment import Shipment, ShipmentNotification
from app.schemas.shipment import (
    DriverProfileOut,
    LocationBrief,
    NotificationOut,
    PoShipmentOption,
    ShipmentOut,
    VehicleBrief,
)
from app.views import bind


def render_shipment(shipment: Shipment) -> dict:
    return bind(ShipmentOut, shipment)


def render_shipments(shipments: list[Shipment]) -> list[dict]:
    return [render_shipment(shipment) for shipment in shipments]


def render_profile(driver, vehicle, email, today: list[Shipment], upcoming: list[Shipment]) -> dict:
    """The signed-in driver's own profile, vehicle and delivery plan."""
    return DriverProfileOut(
        full_name=driver.full_name,
        email=email,
        phone=driver.phone,
        license_number=driver.license_number,
        license_expiry=driver.license_expiry,
        status=driver.status,
        vehicle=VehicleBrief.model_validate(vehicle) if vehicle else None,
        today_total=len(today),
        today_delivered=sum(s.status == "DELIVERED" for s in today),
        today_on_road=sum(s.status in ("DISPATCHED", "IN_TRANSIT") for s in today),
        upcoming=[ShipmentOut.model_validate(s) for s in upcoming],
    ).model_dump(mode="json")


def render_notifications(items: list[ShipmentNotification]) -> list[dict]:
    return [bind(NotificationOut, item) for item in items]


def render_po_options(orders: list) -> list[dict]:
    return [
        PoShipmentOption(
            id=o.id,
            po_number=o.po_number,
            status=o.status,
            supplier_name=o.supplier_name,
            location_id=o.location_id,
            location_name=o.location_name,
            total_quantity=o.total_quantity,
        ).model_dump(mode="json")
        for o in orders
    ]


def render_locations(locations: list) -> list[dict]:
    return [bind(LocationBrief, location) for location in locations]
