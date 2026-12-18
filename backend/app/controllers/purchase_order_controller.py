"""Purchase order controller.

MVC role: Controller. Owned by Tadline Kabir - Feature 12
"Purchase Orders & Goods Receiving".

Workflow
--------
DRAFT              the order can still be edited
SENT               sent to the supplier, goods expected
PARTIALLY_RECEIVED some lines have arrived, more are expected
RECEIVED           everything arrived (supplier delivery record is updated)
CANCELLED          cancelled before any goods arrived
"""

from datetime import date, datetime

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.catalog import Supplier, SupplierProduct
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.purchase_order import (
    RECEIVABLE_STATUSES,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderReceipt,
    PurchaseOrderReceiptItem,
)
from app.models.user import User
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderItemCreate,
    PurchaseOrderItemUpdate,
    PurchaseOrderUpdate,
    ReceiveGoods,
)
from app.views.purchase_order_view import render_order, render_orders


class PurchaseOrderController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def index(
        self,
        *,
        status_filter: str | None = None,
        supplier_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """GET /api/purchase-orders."""
        return render_orders(
            PurchaseOrder.all(
                self.db,
                status_filter=status_filter,
                supplier_id=supplier_id,
                search=search,
                limit=limit,
            )
        )

    def show(self, order_id: int) -> dict:
        """GET /api/purchase-orders/{id}."""
        return render_order(self._order(order_id))

    # ------------------------------------------------------------------ #
    # Draft editing
    # ------------------------------------------------------------------ #
    def store(self, payload: PurchaseOrderCreate, user: User) -> dict:
        """POST /api/purchase-orders - create a draft."""
        supplier = self._supplier(payload.supplier_id)
        if not supplier.is_active:
            raise ConflictError(f"Supplier '{supplier.name}' is inactive")
        self._check_expected_date(payload.expected_date)

        product_ids = [item.product_id for item in payload.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("The same product appears more than once")

        location = self._resolve_location(payload.location_id)
        order = PurchaseOrder(
            po_number=PurchaseOrder.next_number(
                self.db, PurchaseOrder.po_number, "PO"
            ),
            supplier_id=supplier.id,
            location_id=location.id,
            status="DRAFT",
            order_date=date.today(),
            expected_date=payload.expected_date,
            notes=payload.notes or None,
            created_by=user.full_name[:80],
        )
        order.items = [self._build_item(supplier, item) for item in payload.items]
        return render_order(order.save(self.db))

    def update(self, order_id: int, payload: PurchaseOrderUpdate) -> dict:
        """PATCH /api/purchase-orders/{id} - change the details of a draft."""
        order = self._draft(order_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("location_id") is not None:
            data["location_id"] = self._resolve_location(data["location_id"]).id
        else:
            data.pop("location_id", None)
        self._check_expected_date(data.get("expected_date"))
        return render_order(order.update(self.db, data))

    def add_item(self, order_id: int, payload: PurchaseOrderItemCreate) -> dict:
        """POST /api/purchase-orders/{id}/items."""
        order = self._draft(order_id)
        if any(item.product_id == payload.product_id for item in order.items):
            raise ConflictError("That product is already in this order")
        order.items.append(self._build_item(order.supplier, payload))
        return render_order(order.save(self.db))

    def update_item(
        self, order_id: int, item_id: int, payload: PurchaseOrderItemUpdate
    ) -> dict:
        """PATCH /api/purchase-orders/{id}/items/{item_id}."""
        order = self._draft(order_id)
        item = self._item(order, item_id)
        data = payload.model_dump(exclude_unset=True, exclude_none=True)
        for field, value in data.items():
            setattr(item, field, value)
        return render_order(order.save(self.db))

    def remove_item(self, order_id: int, item_id: int) -> dict:
        """DELETE /api/purchase-orders/{id}/items/{item_id}."""
        order = self._draft(order_id)
        item = self._item(order, item_id)
        if len(order.items) == 1:
            raise ConflictError("An order must keep at least one item")
        order.items.remove(item)
        return render_order(order.save(self.db))

    def destroy(self, order_id: int) -> None:
        """DELETE /api/purchase-orders/{id}."""
        order = self._order(order_id)
        if order.status not in {"DRAFT", "CANCELLED"}:
            raise ConflictError("Only draft or cancelled orders can be deleted")
        order.delete(self.db)

    # ------------------------------------------------------------------ #
    # Workflow
    # ------------------------------------------------------------------ #
    def send(self, order_id: int, user: User) -> dict:
        """POST /api/purchase-orders/{id}/send - DRAFT -> SENT."""
        order = self._draft(order_id)
        if not order.items:
            raise ConflictError("Add at least one item before sending the order")
        if not order.supplier.is_active:
            raise ConflictError(f"Supplier '{order.supplier.name}' is inactive")
        return render_order(
            order.update(
                self.db,
                {
                    "status": "SENT",
                    "sent_by": user.full_name[:80],
                    "sent_at": datetime.now(),
                },
            )
        )

    def cancel(self, order_id: int) -> dict:
        """POST /api/purchase-orders/{id}/cancel - only before goods arrive."""
        order = self._order(order_id)
        if order.status not in {"DRAFT", "SENT"} or order.received_total > 0:
            raise ConflictError(
                f"A {order.status.replace('_', ' ').lower()} order cannot be cancelled"
            )
        return render_order(order.update(self.db, {"status": "CANCELLED"}))

    def receive(self, order_id: int, payload: ReceiveGoods, user: User) -> dict:
        """POST /api/purchase-orders/{id}/receive - record one delivery.

        Adds the received quantities to stock at the order's location. When
        every line is complete the order becomes RECEIVED and the supplier's
        on-time delivery record is updated.
        """
        order = self._order(order_id)
        if order.status not in RECEIVABLE_STATUSES:
            raise ConflictError(
                "Goods can only be received on an order that is sent or partially received"
            )

        item_ids = [line.item_id for line in payload.lines]
        if len(item_ids) != len(set(item_ids)):
            raise ValidationError("The same line appears more than once")

        location = order.location or self._resolve_location(None)
        receipt = PurchaseOrderReceipt(
            receipt_number=PurchaseOrderReceipt.next_number(
                self.db, PurchaseOrderReceipt.receipt_number, "GR"
            ),
            received_by=user.full_name[:80],
            note=(payload.note or "").strip() or None,
        )

        for line in payload.lines:
            item = self._item(order, line.item_id)
            if line.quantity > item.remaining_quantity:
                raise ConflictError(
                    f"'{item.product_name}': only {item.remaining_quantity} "
                    f"more unit(s) are expected, not {line.quantity}"
                )
            item.received_quantity += line.quantity
            LocationStock.apply_delta(self.db, item.product, location, line.quantity)
            receipt.items.append(
                PurchaseOrderReceiptItem(item_id=item.id, quantity=line.quantity)
            )
        order.receipts.append(receipt)

        if all(item.remaining_quantity == 0 for item in order.items):
            order.status = "RECEIVED"
            order.completed_at = datetime.now()
            on_time = order.expected_date is None or date.today() <= order.expected_date
            # record_delivery commits everything staged above in one transaction.
            order.supplier.record_delivery(self.db, on_time)
            self.db.refresh(order)
        else:
            order.status = "PARTIALLY_RECEIVED"
            order.save(self.db)
        return render_order(order)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _order(self, order_id: int) -> PurchaseOrder:
        order = PurchaseOrder.find(self.db, order_id)
        if order is None:
            raise NotFoundError(f"Purchase order #{order_id} was not found")
        return order

    def _draft(self, order_id: int) -> PurchaseOrder:
        order = self._order(order_id)
        if order.status != "DRAFT":
            raise ConflictError("Only a draft order can be changed")
        return order

    def _item(self, order: PurchaseOrder, item_id: int) -> PurchaseOrderItem:
        item = PurchaseOrder.find_item(self.db, order.id, item_id)
        if item is None:
            raise NotFoundError(f"Item #{item_id} was not found in this order")
        return item

    def _supplier(self, supplier_id: int) -> Supplier:
        supplier = Supplier.find(self.db, supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier #{supplier_id} was not found")
        return supplier

    def _resolve_location(self, location_id: int | None) -> Location:
        """The chosen receiving location, or the primary warehouse when none is chosen."""
        Location.ensure_defaults(self.db)
        if location_id is None:
            primary = next((loc for loc in Location.all(self.db) if loc.is_primary), None)
            if primary is None:
                raise ConflictError("No primary warehouse is configured")
            return primary
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found")
        return location

    @staticmethod
    def _check_expected_date(expected: date | None) -> None:
        if expected is not None and expected < date.today():
            raise ValidationError("The expected delivery date cannot be in the past")

    def _build_item(
        self, supplier: Supplier, payload: PurchaseOrderItemCreate
    ) -> PurchaseOrderItem:
        product = Product.find(self.db, payload.product_id)
        if product is None:
            raise NotFoundError(f"Product #{payload.product_id} was not found")
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' is inactive")
        price = payload.unit_price
        if price is None:
            link = SupplierProduct.find_link(self.db, supplier.id, product.id)
            price = (
                link.supplier_price
                if link is not None and link.supplier_price is not None
                else product.cost_price
            )
        return PurchaseOrderItem(
            product_id=product.id, quantity=payload.quantity, unit_price=price
        )
