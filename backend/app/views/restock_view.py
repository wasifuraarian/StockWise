"""Restock order view.

MVC role: View. Renders the restock order data the controller passes in.
"""

from app.models.restock import RestockOrder
from app.schemas.restock import RestockOrderOut
from app.views import bind


def render_order(order: RestockOrder) -> dict:
    return bind(RestockOrderOut, order)


def render_orders(orders: list[RestockOrder]) -> list[dict]:
    return [render_order(order) for order in orders]
