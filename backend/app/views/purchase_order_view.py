"""Purchase order view.

MVC role: View. Renders the purchase order data the controller passes in.
"""

from app.models.purchase_order import PurchaseOrder
from app.schemas.purchase_order import PurchaseOrderOut
from app.views import bind


def render_order(order: PurchaseOrder) -> dict:
    return bind(PurchaseOrderOut, order)


def render_orders(orders: list[PurchaseOrder]) -> list[dict]:
    return [render_order(order) for order in orders]
