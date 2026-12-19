"""Purchase order view serializers (MVC: View) - Feature 12."""

from app.models.purchase_order import GoodsReceipt, PurchaseOrder, PurchaseOrderItem


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def render_item(item: PurchaseOrderItem) -> dict:
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "sku": item.sku,
        "unit_symbol": item.unit_symbol,
        "quantity": item.quantity,
        "unit_price": float(item.unit_price or 0),
        "line_total": float(item.line_total),
        "received_quantity": item.received_quantity,
        "remaining_quantity": item.remaining_quantity,
    }


def render_receipt(receipt: GoodsReceipt) -> dict:
    return {
        "id": receipt.id,
        "receipt_number": receipt.receipt_number,
        "received_by": receipt.received_by,
        "received_at": _iso(receipt.received_at),
        "delivery_note": receipt.delivery_note,
        "notes": receipt.notes,
        "on_time": receipt.on_time,
        "total_quantity": receipt.total_quantity,
        "items": [
            {
                "order_item_id": line.order_item_id,
                "product_id": line.product_id,
                "product_name": line.product_name,
                "sku": line.sku,
                "quantity": line.quantity,
            }
            for line in receipt.items
        ],
    }


def render_order(order: PurchaseOrder) -> dict:
    return {
        "id": order.id,
        "po_number": order.po_number,
        "status": order.status,
        "supplier_id": order.supplier_id,
        "supplier_name": order.supplier_name,
        "location_id": order.location_id,
        "location_name": order.location_name,
        "expected_date": _iso(order.expected_date),
        "payment_terms": order.payment_terms,
        "notes": order.notes,
        "rfq_id": order.rfq_id,
        "created_by": order.created_by,
        "sent_by": order.sent_by,
        "sent_at": _iso(order.sent_at),
        "received_at": _iso(order.received_at),
        "cancelled_at": _iso(order.cancelled_at),
        "total_amount": float(order.total_amount),
        "total_quantity": order.total_quantity,
        "total_received_quantity": order.total_received_quantity,
        "created_at": _iso(order.created_at),
        "updated_at": _iso(order.updated_at),
        "items": [render_item(item) for item in order.items],
        "receipts": [render_receipt(receipt) for receipt in order.receipts],
    }


def render_orders(orders: list[PurchaseOrder]) -> list[dict]:
    return [render_order(order) for order in orders]
