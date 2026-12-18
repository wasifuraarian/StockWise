"""Shipment view - Mehedi Hasan Somoy. MVC role: View."""

from app.models.shipment import Shipment, ShipmentNotification
from app.schemas.shipment import LocationBrief, NotificationOut, ShipmentOut
from app.views import bind


def render_shipment(shipment: Shipment) -> dict:
    return bind(ShipmentOut, shipment)


def render_shipments(shipments: list[Shipment]) -> list[dict]:
    return [render_shipment(shipment) for shipment in shipments]


def render_notifications(items: list[ShipmentNotification]) -> list[dict]:
    return [bind(NotificationOut, item) for item in items]


def render_locations(locations: list) -> list[dict]:
    return [bind(LocationBrief, location) for location in locations]
