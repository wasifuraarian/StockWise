"""Shipment view - Mehedi Hasan Somoy. MVC role: View."""

from app.models.shipment import Shipment
from app.schemas.shipment import ShipmentOut
from app.views import bind


def render_shipment(shipment: Shipment) -> dict:
    return bind(ShipmentOut, shipment)


def render_shipments(shipments: list[Shipment]) -> list[dict]:
    return [render_shipment(shipment) for shipment in shipments]
