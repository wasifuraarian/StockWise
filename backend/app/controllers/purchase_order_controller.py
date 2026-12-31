"""Purchase order controller.

MVC role: Controller - Feature 12 "Purchase Orders & Goods Receiving".

Workflow:  DRAFT -> SENT -> PARTIALLY_RECEIVED -> RECEIVED   (CANCELLED from DRAFT / SENT)

Every delivery the warehouse records becomes a goods receipt. Only the quantity
that arrived in that delivery is added to stock, so partial deliveries can never
be counted twice.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.alert import Alert
from app.models.catalog import Supplier, SupplierProduct
from app.models.location import WAREHOUSE, Location, LocationStock
from app.models.product import Product
from app.models.purchase_order import (
    RECEIVABLE_STATUSES,
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
)
from app.models.user import User
from app.schemas.purchase_order import (
    GoodsReceiveRequest,
    PurchaseOrderCreate,
    PurchaseOrderItemIn,
    PurchaseOrderUpdate,
)
from app.views.purchase_order_view import render_order, render_orders


class PurchaseOrderController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def options(self) -> dict:
        """GET /api/purchase-orders/options - everything the order form needs in one call."""
        warehouses = [
            {"id": loc.id, "name": loc.name, "is_primary": loc.is_primary}
            for loc in Location.ensure_defaults(self.db)
            if loc.kind == WAREHOUSE
        ]
        suppliers = []
        for supplier in Supplier.search(self.db, active=True):
            rows = SupplierProduct.rows_for_supplier(self.db, supplier.id)
            suppliers.append(
                {
                    "id": supplier.id,
                    "code": supplier.code,
                    "name": supplier.name,
                    "payment_terms": supplier.payment_terms,
                    "products": [
                        {
                            "product_id": product.id,
                            "supplier_price": (
                                float(link.supplier_price)
                                if link.supplier_price is not None
                                else None
                            ),
                            "lead_time_days": link.lead_time_days,
                        }
                        for link, product in rows
                    ],
                }
            )
        products = [
            {
                "id": product.id,
                "name": product.name,
                "sku": product.sku,
                "unit_symbol": product.unit_symbol,
                "cost_price": float(product.cost_price or 0),
            }
            for product in Product.all(self.db)
        ]
        return {"warehouses": warehouses, "suppliers": suppliers, "products": products}

    def index(
        self,
        *,
        status_filter: str | None = None,
        supplier_id: int | None = None,
        search: str | None = None,
        limit: int = 200,
    ) -> list[dict]:
        """GET /api/purchase-orders."""
        orders = PurchaseOrder.all(
            self.db,
            status_filter=status_filter,
            supplier_id=supplier_id,
            search=search,
            limit=limit,
        )
        return render_orders(orders)

    def show(self, order_id: int) -> dict:
        """GET /api/purchase-orders/{id}."""
        return render_order(self._order(order_id))

    # ------------------------------------------------------------------ #
    # Draft stage
    # ------------------------------------------------------------------ #
    def store(self, payload: PurchaseOrderCreate, user: User | None = None) -> dict:
        """POST /api/purchase-orders - create a DRAFT order."""
        supplier = self._supplier(payload.supplier_id)
        location = self._warehouse(payload.location_id)
        order = PurchaseOrder(
            po_number=PurchaseOrder.next_number(self.db, PurchaseOrder.po_number, "PO"),
            supplier_id=supplier.id,
            location_id=location.id,
            status="DRAFT",
            expected_date=payload.expected_date,
            payment_terms=payload.payment_terms or supplier.payment_terms,
            notes=payload.notes,
            rfq_id=payload.rfq_id,
            created_by=user.full_name[:80] if user else None,
        )
        order.items = self._build_items(supplier, payload.items)
        return render_order(order.save(self.db))

    def update(self, order_id: int, payload: PurchaseOrderUpdate) -> dict:
        """PATCH /api/purchase-orders/{id} - edit a DRAFT order."""
        order = self._order(order_id)
        if order.status != "DRAFT":
            raise ConflictError(
                f"Only draft orders can be edited (this one is {order.status.lower()})."
            )
        sent = payload.model_dump(exclude_unset=True)

        supplier = order.supplier
        if sent.get("supplier_id") is not None and sent["supplier_id"] != order.supplier_id:
            supplier = self._supplier(sent["supplier_id"])
            order.supplier_id = supplier.id
            order.supplier = supplier
            if "payment_terms" not in sent:
                order.payment_terms = supplier.payment_terms
        if sent.get("location_id") is not None:
            location = self._warehouse(sent["location_id"])
            order.location_id = location.id
            order.location = location
        if "expected_date" in sent:
            order.expected_date = sent["expected_date"]
        if "payment_terms" in sent:
            order.payment_terms = sent["payment_terms"] or supplier.payment_terms
        if "notes" in sent:
            order.notes = sent["notes"]
        if payload.items is not None:
            order.items = self._build_items(supplier, payload.items)
        return render_order(order.save(self.db))

    def destroy(self, order_id: int) -> None:
        """DELETE /api/purchase-orders/{id}."""
        order = self._order(order_id)
        if order.status not in {"DRAFT", "CANCELLED"}:
            raise ConflictError("Only draft or cancelled orders can be deleted.")
        order.delete(self.db)

    # ------------------------------------------------------------------ #
    # Workflow actions
    # ------------------------------------------------------------------ #
    def send(self, order_id: int, user: User | None = None) -> dict:
        """POST /api/purchase-orders/{id}/send - DRAFT -> SENT."""
        order = self._order(order_id)
        if order.status != "DRAFT":
            raise ConflictError(f"Only draft orders can be sent (this one is {order.status.lower()}).")
        if not order.items:
            raise ValidationError("Add at least one product before sending the order.")
        if not order.supplier.is_active:
            raise ConflictError(f"Supplier '{order.supplier.name}' is inactive.")
        order.status = "SENT"
        order.sent_at = datetime.now()
        order.sent_by = user.full_name[:80] if user else None
        self.db.commit()
        self.db.refresh(order)
        return render_order(order)

    def cancel(self, order_id: int) -> dict:
        """POST /api/purchase-orders/{id}/cancel - only before any goods arrived."""
        order = self._order(order_id)
        if order.status not in {"DRAFT", "SENT"} or order.receipts:
            raise ConflictError("An order cannot be cancelled once goods have been received.")
        order.status = "CANCELLED"
        order.cancelled_at = datetime.now()
        self.db.commit()
        self.db.refresh(order)
        return render_order(order)

    def receive(
        self, order_id: int, payload: GoodsReceiveRequest, user: User | None = None
    ) -> dict:
        """POST /api/purchase-orders/{id}/receive - record one delivery.

        Adds the delivered quantities to the order's warehouse stock, stores a
        goods receipt, and moves the order to PARTIALLY_RECEIVED or RECEIVED.
        """
        order = PurchaseOrder.find_for_update(self.db, order_id)
        if order is None:
            raise NotFoundError(f"Purchase order #{order_id} was not found")
        if order.status not in RECEIVABLE_STATUSES:
            raise ConflictError(
                f"Goods can only be received for a sent order (this one is {order.status.lower()})."
            )

        quantities = self._delivery_quantities(order, payload)
        total_now = sum(quantities.values())
        if total_now <= 0:
            raise ValidationError("Enter at least 1 unit received.")

        now = datetime.now()
        # Without a promised date, timeliness cannot be verified. Store False for
        # the non-null receipt column, but exclude this receipt from performance metrics.
        on_time = order.expected_date is not None and now.date() <= order.expected_date
        receipt = GoodsReceipt(
            receipt_number=GoodsReceipt.next_number(self.db, GoodsReceipt.receipt_number, "GRN"),
            received_by=user.full_name[:80] if user else None,
            received_at=now,
            delivery_note=payload.delivery_note,
            notes=payload.notes,
            on_time=on_time,
        )
        for item in order.items:
            delivered = quantities.get(item.id, 0)
            if delivered <= 0:
                continue
            LocationStock.apply_delta(self.db, item.product, order.location, delivered)
            item.received_quantity += delivered
            receipt.items.append(
                GoodsReceiptItem(
                    order_item_id=item.id, product_id=item.product_id, quantity=delivered
                )
            )
        order.receipts.append(receipt)

        if order.is_fully_received:
            order.status = "RECEIVED"
            order.received_at = now
        else:
            order.status = "PARTIALLY_RECEIVED"
        supplier = order.supplier
        self.db.commit()
        self.db.refresh(order)

        if order.expected_date is not None:
            self._rate_supplier_safely(supplier, on_time)
        self._sync_alerts_safely()
        return render_order(self._order(order_id))

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _order(self, order_id: int) -> PurchaseOrder:
        order = PurchaseOrder.find(self.db, order_id)
        if order is None:
            raise NotFoundError(f"Purchase order #{order_id} was not found")
        return order

    def _supplier(self, supplier_id: int) -> Supplier:
        supplier = Supplier.find(self.db, supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier #{supplier_id} was not found")
        if not supplier.is_active:
            raise ConflictError(f"Supplier '{supplier.name}' is inactive")
        return supplier

    def _warehouse(self, location_id: int | None) -> Location:
        locations = Location.ensure_defaults(self.db)
        if location_id is None:
            warehouses = [loc for loc in locations if loc.kind == WAREHOUSE]
            if not warehouses:
                raise ValidationError("No warehouse exists to receive the goods.")
            return next((loc for loc in warehouses if loc.is_primary), warehouses[0])
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found")
        if location.kind != WAREHOUSE:
            raise ValidationError("Purchased goods must be delivered to a warehouse.")
        return location

    def _build_items(
        self, supplier: Supplier, lines: list[PurchaseOrderItemIn]
    ) -> list[PurchaseOrderItem]:
        product_ids = [line.product_id for line in lines]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("The same product appears more than once.")
        built = []
        for line in lines:
            product = Product.find(self.db, line.product_id)
            if product is None:
                raise NotFoundError(f"Product #{line.product_id} was not found")
            if not product.is_active:
                raise ConflictError(f"Product '{product.name}' is inactive")
            price = line.unit_price
            if price is None:
                link = SupplierProduct.find_link(self.db, supplier.id, product.id)
                if link is not None and link.supplier_price is not None:
                    price = Decimal(link.supplier_price)
                else:
                    price = Decimal(product.cost_price or 0)
            built.append(
                PurchaseOrderItem(
                    product_id=product.id,
                    quantity=line.quantity,
                    unit_price=Decimal(price).quantize(Decimal("0.01")),
                    received_quantity=0,
                )
            )
        return built

    @staticmethod
    def _delivery_quantities(order: PurchaseOrder, payload: GoodsReceiveRequest) -> dict[int, int]:
        """item id -> units that arrived in this delivery (validated against what is outstanding)."""
        by_id = {item.id: item for item in order.items}
        if payload.items is None:
            return {item.id: item.remaining_quantity for item in order.items}
        requested: dict[int, int] = {}
        for entry in payload.items:
            if entry.item_id not in by_id:
                raise NotFoundError(f"Unknown order item id: {entry.item_id}")
            if entry.item_id in requested:
                raise ValidationError("The same order line appears more than once.")
            requested[entry.item_id] = entry.quantity
        for item_id, quantity in requested.items():
            item = by_id[item_id]
            if quantity > item.remaining_quantity:
                raise ValidationError(
                    f"Cannot receive {quantity} of '{item.product_name}'; "
                    f"only {item.remaining_quantity} unit(s) are still outstanding."
                )
        return requested

    def _rate_supplier_safely(self, supplier: Supplier, on_time: bool) -> None:
        """Count the delivery in the supplier's rating (Feature 14 owns the counters)."""
        try:
            supplier.record_delivery(self.db, on_time)
        except Exception:
            self.db.rollback()

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
