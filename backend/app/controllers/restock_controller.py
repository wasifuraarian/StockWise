"""Shop restock order controller.

MVC role: Controller. Owned by Md Moniruzzaman - "Shop Restock Orders".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.product import Product
from app.models.restock import RestockItem, RestockOrder
from app.schemas.restock import (
    RestockItemCreate,
    RestockOrderCreate,
    RestockStatusUpdate,
)
from app.views.restock_view import render_order, render_orders

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"APPROVED", "CANCELLED"},
    "APPROVED": {"ORDERED", "CANCELLED"},
    "ORDERED": {"RECEIVED", "CANCELLED"},
    "RECEIVED": set(),
    "CANCELLED": set(),
}
EDITABLE_STATUSES = {"PENDING", "APPROVED"}


class RestockOrderController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def index(
        self,
        *,
        status_filter: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """GET /api/restock-orders."""
        orders = RestockOrder.all(
            self.db, status_filter=status_filter, search=search, limit=limit
        )
        return render_orders(orders)

    def show(self, order_id: int) -> dict:
        """GET /api/restock-orders/{id}."""
        return render_order(self._order(order_id))

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #
    def store(self, payload: RestockOrderCreate) -> dict:
        """POST /api/restock-orders - open a new request."""
        data = payload.model_dump()
        items = data["items"]
        product_ids = [item["product_id"] for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("The same product appears more than once")

        order = RestockOrder(
            order_number=RestockOrder.next_number(
                self.db, RestockOrder.order_number, "RT"
            ),
            shop_name=data["shop_name"],
            requested_by=data["requested_by"],
            notes=data.get("notes"),
        )
        order.items = [self._item(item) for item in items]
        return render_order(order.save(self.db))

    def update_status(self, order_id: int, payload: RestockStatusUpdate) -> dict:
        """PATCH /api/restock-orders/{id}/status - walk the order workflow.

        Receiving an order adds every line quantity back to stock.
        """
        order = self._order(order_id)
        target = payload.status
        if target == order.status:
            return render_order(order)
        if target not in ALLOWED_TRANSITIONS[order.status]:
            raise ConflictError(
                f"Cannot move a {order.status.lower()} order to {target.lower()}. "
                f"Allowed: {sorted(ALLOWED_TRANSITIONS[order.status]) or 'none'}"
            )
        if target == "RECEIVED":
            for item in order.items:
                product = Product.find(self.db, item.product_id)
                if product is not None:
                    product.adjust_stock(item.quantity)
        return render_order(order.update(self.db, {"status": target}))

    def add_item(self, order_id: int, payload: RestockItemCreate) -> dict:
        """POST /api/restock-orders/{id}/items."""
        order = self._order(order_id)
        self._ensure_editable(order)
        if any(item.product_id == payload.product_id for item in order.items):
            raise ConflictError("That product is already in this order")
        order.items.append(self._item(payload.model_dump()))
        return render_order(order.save(self.db))

    def remove_item(self, order_id: int, item_id: int) -> dict:
        """DELETE /api/restock-orders/{id}/items/{item_id}."""
        order = self._order(order_id)
        self._ensure_editable(order)
        item = RestockOrder.find_item(self.db, order.id, item_id)
        if item is None:
            raise NotFoundError(f"Item #{item_id} was not found")
        if len(order.items) == 1:
            raise ConflictError("An order must keep at least one item")
        order.items.remove(item)
        return render_order(order.save(self.db))

    def destroy(self, order_id: int) -> None:
        """DELETE /api/restock-orders/{id}."""
        order = self._order(order_id)
        if order.status not in {"PENDING", "CANCELLED"}:
            raise ConflictError("Only pending or cancelled orders can be deleted")
        order.delete(self.db)

    # ------------------------------------------------------------------ #
    # Business rules / request helpers
    # ------------------------------------------------------------------ #
    def _order(self, order_id: int) -> RestockOrder:
        order = RestockOrder.find(self.db, order_id)
        if order is None:
            raise NotFoundError(f"Restock order #{order_id} was not found")
        return order

    def _ensure_editable(self, order: RestockOrder) -> None:
        if order.status not in EDITABLE_STATUSES:
            raise ConflictError(
                f"Items can only change while the order is {sorted(EDITABLE_STATUSES)}"
            )

    def _item(self, data: dict) -> RestockItem:
        product = Product.find(self.db, data["product_id"])
        if product is None:
            raise NotFoundError(f"Product #{data['product_id']} was not found")
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' is inactive")
        return RestockItem(**data)
