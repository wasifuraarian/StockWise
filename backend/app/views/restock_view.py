"""View serializers for Shop Restock Orders (MVC: View)."""

from app.models.restock import RestockItem, RestockOrder


def render_item(item: RestockItem) -> dict:
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "sku": item.sku,
        "unit_symbol": item.unit_symbol,
        "quantity": item.quantity,
        "approved_quantity": item.approved_quantity,
        "approved_target": item.approved_target,
        "dispatched_quantity": item.dispatched_quantity,
        "received_quantity": item.received_quantity,
        "remaining_to_dispatch": item.remaining_to_dispatch,
        "remaining_to_receive": item.remaining_to_receive,
        "outstanding_quantity": item.outstanding_quantity,
        "note": item.note,
    }


def render_order(order: RestockOrder) -> dict:
    return {
        "id": order.id,
        "order_number": order.order_number,
        "shop_name": order.shop_name,
        "location_id": order.location_id,
        "location_name": order.location_name,
        "source_location_id": order.source_location_id,
        "source_location_name": order.source_location_name,
        "shipment_id": order.shipment_id,
        "shipment_number": order.shipment_number,
        "shipment_status": order.shipment_status,
        "requested_by": order.requested_by,
        "status": order.status,
        "expected_date": order.expected_date.isoformat() if order.expected_date else None,
        "notes": order.notes,
        "approved_by": order.approved_by,
        "approved_at": order.approved_at.isoformat() if order.approved_at else None,
        "dispatched_by": order.dispatched_by,
        "dispatched_at": order.dispatched_at.isoformat() if order.dispatched_at else None,
        "received_by": order.received_by,
        "received_at": order.received_at.isoformat() if order.received_at else None,
        "total_quantity": order.total_quantity,
        "total_approved_quantity": order.total_approved_quantity,
        "total_dispatched_quantity": order.total_dispatched_quantity,
        "total_received_quantity": order.total_received_quantity,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        "items": [render_item(item) for item in order.items],
    }


def render_orders(orders: list[RestockOrder]) -> list[dict]:
    return [render_order(order) for order in orders]
