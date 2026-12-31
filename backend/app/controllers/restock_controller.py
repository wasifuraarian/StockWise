"""Shop restock order controller.

MVC role: Controller. Owned by Md Moniruzzaman - "Shop Restock Orders".

Two supported flows:
  * Warehouse flow  (order has a source warehouse):
        PENDING -> APPROVED -> DISPATCHED -> PARTIALLY_RECEIVED/RECEIVED
    Stock leaves the warehouse on dispatch and reaches the shop only for the
    quantity the shop confirms on receipt.
  * Supplier flow   (no source warehouse):
        PENDING -> APPROVED -> ORDERED -> PARTIALLY_RECEIVED/RECEIVED
    There is no dispatch step; the shop confirms what the supplier delivered.

Every state-changing action locks the order (and the products it touches) so two
people acting at once cannot double-count stock.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import (
    RESTOCK_APPROVERS,
    RESTOCK_DISPATCHERS,
    RESTOCK_RECEIVERS,
    RESTOCK_REQUESTERS,
    ForbiddenError,
)
from app.core.product_helpers import lock_products
from app.models.alert import Alert
from app.models.batch_moves import deliver_batches, send_batches
from app.models.location import Location, LocationStock, SHOP, WAREHOUSE
from app.models.product import Product
from app.models.restock import RestockItem, RestockOrder
from app.models.shipment import Shipment, ShipmentEvent, ShipmentNotification
from app.models.user import User
from app.schemas.restock import (
    RestockApproveRequest,
    RestockDispatchRequest,
    RestockItemCreate,
    RestockOrderCreate,
    RestockReceiveRequest,
    RestockStatusUpdate,
)
from app.views.restock_view import render_order, render_orders

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"APPROVED", "CANCELLED"},
    "APPROVED": {"ORDERED", "DISPATCHED", "RECEIVED", "CANCELLED"},
    "ORDERED": {"DISPATCHED", "RECEIVED", "CANCELLED"},
    "DISPATCHED": {"RECEIVED"},
    "PARTIALLY_RECEIVED": {"DISPATCHED", "RECEIVED"},
    "RECEIVED": set(),
    "CANCELLED": set(),
}
# Statuses in which goods may still be dispatched or received.
ACTIVE_FLOW_STATUSES = {"APPROVED", "ORDERED", "DISPATCHED", "PARTIALLY_RECEIVED"}
EDITABLE_STATUSES = {"PENDING"}
CANCELLABLE_STATUSES = {"PENDING", "APPROVED", "ORDERED"}


def _role(user: User | None) -> str:
    return ((getattr(user, "role", None) or "CASHIER")).upper()


class RestockOrderController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def locations(self) -> list[dict]:
        """GET /api/restock-orders/locations."""
        return [
            {
                "id": loc.id,
                "name": loc.name,
                "kind": loc.kind,
                "is_primary": loc.is_primary,
            }
            for loc in Location.ensure_defaults(self.db)
        ]

    def index(
        self,
        *,
        status_filter: str | None = None,
        location_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """GET /api/restock-orders."""
        orders = RestockOrder.all(
            self.db,
            status_filter=status_filter,
            location_id=location_id,
            search=search,
            limit=limit,
        )
        return render_orders(orders)

    def show(self, order_id: int) -> dict:
        """GET /api/restock-orders/{id}."""
        return render_order(self._order(order_id))

    # ------------------------------------------------------------------ #
    # Create & edit items
    # ------------------------------------------------------------------ #
    def store(self, payload: RestockOrderCreate, user: User | None = None) -> dict:
        """POST /api/restock-orders - open a new request."""
        data = payload.model_dump()
        items = data["items"]
        product_ids = [item["product_id"] for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("The same product appears more than once")

        Location.ensure_defaults(self.db)
        location_id = data.get("location_id")
        shop_name = data.get("shop_name")
        if location_id is not None:
            dest = self._location(location_id)
            shop_name = dest.name
        elif shop_name:
            matched = self._match_location_by_name(shop_name)
            if matched is not None:
                location_id = matched.id
                shop_name = matched.name
        else:
            raise ValidationError("Select a destination location or provide shop_name")

        source_location_id = data.get("source_location_id")
        if source_location_id is not None:
            src = self._location(source_location_id)
            if location_id is not None and src.id == location_id:
                raise ValidationError("Source warehouse and destination location must differ")
            if src.kind != WAREHOUSE:
                raise ValidationError("Source location must be a warehouse")

        requested_by = data.get("requested_by") or (user.full_name[:80] if user else "Staff")

        # Order numbers are generated from the table, so two simultaneous requests can
        # collide on the UNIQUE constraint. Retry with a fresh number instead of a 500.
        for attempt in range(3):
            order = RestockOrder(
                order_number=RestockOrder.next_number(self.db, RestockOrder.order_number, "RT"),
                shop_name=shop_name[:100],
                location_id=location_id,
                source_location_id=source_location_id,
                requested_by=requested_by[:80],
                expected_date=data.get("expected_date"),
                notes=data.get("notes"),
            )
            order.items = [self._item(item) for item in items]
            try:
                saved = order.save(self.db)
                return render_order(saved)
            except IntegrityError:
                self.db.rollback()
                if attempt == 2:
                    raise ConflictError("Could not allocate a unique order number. Please try again.")
        raise ConflictError("Could not create the order. Please try again.")  # pragma: no cover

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
    # Simple status transition (role-checked here, not only in the router)
    # ------------------------------------------------------------------ #
    def update_status(
        self, order_id: int, payload: RestockStatusUpdate, user: User | None = None
    ) -> dict:
        """PATCH /api/restock-orders/{id}/status - walk the order workflow."""
        order = self._order(order_id)
        target = payload.status
        if target == order.status:
            return render_order(order)

        if target == "PARTIALLY_RECEIVED":
            raise ValidationError(
                "An order becomes partially received when you record received units. "
                "Use the Receive action instead."
            )

        self._check_status_permission(order, target, user)

        if target not in ALLOWED_TRANSITIONS[order.status]:
            raise ConflictError(
                f"Cannot move a {order.status.lower()} order to {target.lower()}. "
                f"Allowed: {sorted(ALLOWED_TRANSITIONS[order.status]) or 'none'}"
            )
        if target == "CANCELLED" and order.status not in CANCELLABLE_STATUSES:
            raise ConflictError("Cannot cancel an order after goods have been dispatched.")

        if target == "APPROVED":
            return self.approve(order_id, RestockApproveRequest(), user)
        if target == "DISPATCHED":
            return self.dispatch(order_id, RestockDispatchRequest(), user)
        if target == "RECEIVED":
            return self.receive(order_id, RestockReceiveRequest(close_short=True), user)

        return render_order(order.update(self.db, {"status": target}))

    @staticmethod
    def _check_status_permission(order: RestockOrder, target: str, user: User | None) -> None:
        """A shop manager may receive, but must not approve, order or dispatch their own order."""
        if user is None:
            return
        if target in {"APPROVED", "ORDERED"}:
            allowed, action = RESTOCK_APPROVERS, "approve restock orders"
        elif target == "DISPATCHED":
            allowed, action = RESTOCK_DISPATCHERS, "dispatch restock orders"
        elif target == "RECEIVED":
            allowed, action = RESTOCK_RECEIVERS, "receive restock orders"
        elif target == "CANCELLED":
            if order.status == "PENDING":
                allowed, action = RESTOCK_REQUESTERS, "cancel pending restock orders"
            else:
                allowed, action = RESTOCK_APPROVERS, "cancel approved restock orders"
        else:
            allowed, action = RESTOCK_APPROVERS, "change this restock order"
        if _role(user) not in allowed:
            raise ForbiddenError(f"Your role is not allowed to {action}.")

    # ------------------------------------------------------------------ #
    # Workflow actions (partial approve / dispatch / receive)
    # ------------------------------------------------------------------ #
    def approve(
        self, order_id: int, payload: RestockApproveRequest, user: User | None = None
    ) -> dict:
        """POST /api/restock-orders/{id}/approve - approve full or partial quantities."""
        order = self._locked_order(order_id)
        if order.status != "PENDING":
            raise ConflictError(f"Only pending orders can be approved (currently {order.status}).")

        source: Location | None = None
        if payload.source_location_id is not None:
            source = self._location(payload.source_location_id)
            if source.kind != WAREHOUSE:
                raise ValidationError("Source location must be a warehouse")
            if order.location_id is not None and source.id == order.location_id:
                raise ValidationError("Source warehouse and destination location must differ")

        qty_map = {entry.item_id: entry.quantity for entry in (payload.items or [])}
        item_ids = {item.id for item in order.items}
        unknown = set(qty_map) - item_ids
        if unknown:
            raise NotFoundError(f"Unknown order item id(s): {sorted(unknown)}")

        approved_by_item: dict[int, int] = {}
        for item in order.items:
            approved = qty_map.get(item.id, item.quantity)
            if approved > item.quantity:
                raise ValidationError(
                    f"Approved quantity for '{item.product_name}' ({approved}) "
                    f"cannot exceed requested ({item.quantity})."
                )
            approved_by_item[item.id] = approved
        if sum(approved_by_item.values()) == 0:
            raise ValidationError("Approve at least 1 unit across the order, or cancel it instead.")

        # All checks passed - now change data.
        if source is not None:
            order.source_location_id = source.id
        for item in order.items:
            item.approved_quantity = approved_by_item[item.id]
        if payload.notes:
            order.notes = self._append_note(order.notes, f"Approved: {payload.notes}")
        order.status = "APPROVED"
        order.approved_by = user.full_name[:80] if user else "Manager"
        order.approved_at = datetime.now()
        self.db.commit()
        self.db.refresh(order)
        return render_order(order)

    def dispatch(
        self, order_id: int, payload: RestockDispatchRequest, user: User | None = None
    ) -> dict:
        """POST /api/restock-orders/{id}/dispatch - send full or partial units from a warehouse.

        Dispatch always needs a source warehouse: the units leave that warehouse now
        and only reach the shop when the shop confirms receipt. Orders placed with an
        outside supplier have no dispatch step; they are received directly.
        """
        order = self._locked_order(order_id)
        if order.status not in ACTIVE_FLOW_STATUSES:
            raise ConflictError(
                f"Cannot dispatch an order in {order.status} status. Approve it first."
            )

        # ---- resolve and validate the source warehouse (nothing is changed yet) ----
        source_location: Location | None = None
        if payload.source_location_id is not None:
            source_location = self._location(payload.source_location_id)
            if (
                order.source_location_id is not None
                and order.source_location_id != source_location.id
                and order.total_dispatched_quantity > 0
            ):
                raise ConflictError("Cannot switch source warehouse after a partial dispatch.")
        elif order.source_location_id is not None:
            source_location = Location.find(self.db, order.source_location_id)

        if source_location is None:
            raise ValidationError(
                "Choose the source warehouse to dispatch from. "
                "(Supplier orders without a warehouse are received directly, not dispatched.)"
            )
        if source_location.kind != WAREHOUSE:
            raise ValidationError("Dispatch origin must be a warehouse.")
        if order.location_id is not None and source_location.id == order.location_id:
            raise ValidationError("Source warehouse and destination location must differ.")

        dest_location = Location.find(self.db, order.location_id) if order.location_id else None

        qty_map = {entry.item_id: entry.quantity for entry in (payload.items or [])}
        item_ids = {item.id for item in order.items}
        unknown = set(qty_map) - item_ids
        if unknown:
            raise NotFoundError(f"Unknown order item id(s): {sorted(unknown)}")

        # ---- plan the lines under a product lock so the stock figure cannot change ----
        lock_products(self.db, [item.product_id for item in order.items])
        planned: list[tuple[RestockItem, Product, int]] = []
        total_now = 0
        for item in order.items:
            remaining = item.remaining_to_dispatch
            delta = qty_map.get(item.id, remaining)
            if delta == 0:
                continue
            if delta > remaining:
                raise ValidationError(
                    f"Cannot dispatch {delta} of '{item.product_name}'; "
                    f"only {remaining} approved unit(s) remain."
                )
            product = Product.find(self.db, item.product_id)
            if product is None:
                raise NotFoundError(f"Product #{item.product_id} was not found")
            available = LocationStock.quantity_at(self.db, product, source_location)
            if available < delta:
                raise ConflictError(
                    f"Insufficient stock for '{product.name}' at {source_location.name}: "
                    f"available {available}, trying to dispatch {delta}."
                )
            planned.append((item, product, delta))
            total_now += delta

        if total_now == 0:
            raise ValidationError("Enter at least 1 unit to dispatch.")

        # ---- validate the optional shipment BEFORE touching stock ----
        if payload.create_shipment:
            if dest_location is None:
                raise ValidationError("Creating a shipment needs a destination shop on the order.")
            if dest_location.kind != SHOP:
                raise ValidationError("Automatic shipments require a WAREHOUSE source and a SHOP destination.")
            if order.shipment_id is not None:
                raise ConflictError(
                    f"This order already has shipment {order.shipment_number}. "
                    "Untick 'create shipment' to dispatch the remaining units."
                )

        # ---- apply ----
        order.source_location_id = source_location.id
        for item, product, delta in planned:
            send_batches(self.db, "RESTOCK", item.id, product, source_location, delta)
            LocationStock.apply_delta(self.db, product, source_location, -delta)
            item.dispatched_quantity += delta
            if item.approved_quantity is None:
                item.approved_quantity = item.quantity

        if payload.create_shipment:
            weight_kg = payload.shipment_weight_kg or max(1, total_now)
            shipment_number = Shipment.next_number(self.db, Shipment.shipment_number, "SHP")
            shipment = Shipment(
                shipment_number=shipment_number,
                origin_location_id=source_location.id,
                destination_location_id=dest_location.id,
                weight_kg=weight_kg,
                status="PACKED",
            )
            shipment.events.append(ShipmentEvent(status="PACKED"))
            shipment.notifications.append(
                ShipmentNotification(
                    location_id=dest_location.id,
                    message=(
                        f"{shipment_number} packed for {order.order_number} "
                        f"from {source_location.name} to {dest_location.name} ({weight_kg} kg)"
                    ),
                )
            )
            self.db.add(shipment)
            self.db.flush()
            order.shipment_id = shipment.id

        if payload.notes:
            order.notes = self._append_note(order.notes, f"Dispatched ({total_now}): {payload.notes}")
        order.status = "DISPATCHED"
        order.dispatched_by = user.full_name[:80] if user else "Warehouse"
        order.dispatched_at = datetime.now()
        self.db.commit()
        self.db.refresh(order)
        self._sync_alerts_safely()
        return render_order(order)

    def receive(
        self, order_id: int, payload: RestockReceiveRequest, user: User | None = None
    ) -> dict:
        """POST /api/restock-orders/{id}/receive - the shop confirms the units that arrived.

        Only the newly confirmed delta is added to stock, so partial deliveries can
        never double-count inventory.
        """
        order = self._locked_order(order_id)
        if order.status not in ACTIVE_FLOW_STATUSES:
            raise ConflictError(f"Cannot receive goods for an order in {order.status} status.")
        if order.source_location_id is not None and order.total_dispatched_quantity == 0:
            raise ConflictError(
                "The warehouse has not dispatched anything for this order yet, so there is nothing to receive."
            )

        dest_location = Location.find(self.db, order.location_id) if order.location_id else None
        qty_map = {entry.item_id: entry.quantity for entry in (payload.items or [])}
        item_ids = {item.id for item in order.items}
        unknown = set(qty_map) - item_ids
        if unknown:
            raise NotFoundError(f"Unknown order item id(s): {sorted(unknown)}")

        # ---- plan and validate everything first ----
        lock_products(self.db, [item.product_id for item in order.items])
        planned: list[tuple[RestockItem, Product, int]] = []
        for item in order.items:
            remaining = item.remaining_to_receive
            delta = qty_map.get(item.id, remaining)
            if delta == 0:
                continue
            if delta > remaining:
                raise ValidationError(
                    f"Cannot receive {delta} of '{item.product_name}'; "
                    f"only {remaining} unit(s) remain expected."
                )
            product = Product.find(self.db, item.product_id)
            if product is None:
                raise NotFoundError(f"Product #{item.product_id} was not found")
            planned.append((item, product, delta))

        total_now = sum(delta for _, _, delta in planned)
        if total_now == 0 and not payload.close_short:
            raise ValidationError("Enter at least 1 unit received.")

        delta_by_item = {item.id: delta for item, _, delta in planned}
        after = {item.id: item.received_quantity + delta_by_item.get(item.id, 0) for item in order.items}
        total_after = sum(after.values())
        all_approved_received = all(after[item.id] >= item.approved_target for item in order.items)

        if payload.close_short:
            if total_after == 0:
                raise ValidationError("Nothing has been received yet, so the order cannot be closed short.")
            if any(after[item.id] < item.dispatched_quantity for item in order.items):
                raise ValidationError(
                    "Some dispatched units have not arrived yet. Receive them before closing the order short."
                )

        # ---- apply ----
        for item, product, delta in planned:
            if dest_location is not None:
                LocationStock.apply_delta(self.db, product, dest_location, delta)
                deliver_batches(self.db, "RESTOCK", item.id, product, dest_location, delta)
            else:
                product.adjust_stock(delta)
            if item.approved_quantity is None:
                item.approved_quantity = item.quantity
            item.received_quantity += delta

        if all_approved_received or payload.close_short:
            order.status = "RECEIVED"
        elif total_after > 0:
            order.status = "PARTIALLY_RECEIVED"

        if payload.notes:
            order.notes = self._append_note(order.notes, f"Received ({total_now}): {payload.notes}")
        order.received_by = user.full_name[:80] if user else "Staff"
        order.received_at = datetime.now()
        self.db.commit()
        self.db.refresh(order)
        self._sync_alerts_safely()
        return render_order(order)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _order(self, order_id: int) -> RestockOrder:
        order = RestockOrder.find(self.db, order_id)
        if order is None:
            raise NotFoundError(f"Restock order #{order_id} was not found")
        return order

    def _locked_order(self, order_id: int) -> RestockOrder:
        """Load an order after taking a row lock on it for the rest of the transaction."""
        self.db.execute(
            select(RestockOrder.id).where(RestockOrder.id == order_id).with_for_update()
        ).all()
        return self._order(order_id)

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found")
        return location

    def _match_location_by_name(self, name: str) -> Location | None:
        target = name.strip().lower()
        for loc in Location.ensure_defaults(self.db):
            if loc.name.strip().lower() == target:
                return loc
        return None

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

    @staticmethod
    def _append_note(existing: str | None, addition: str) -> str:
        text = f"{existing}\n{addition}" if existing else addition
        return text[:2000]

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
