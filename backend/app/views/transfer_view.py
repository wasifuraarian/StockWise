"""View serializers for Cross-location inventory & transfers (MVC: View)."""

from app.models.transfer import StockTransfer, StockTransferItem


def render_item(item: StockTransferItem) -> dict:
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "sku": item.sku,
        "unit_symbol": item.unit_symbol,
        "quantity": item.quantity,
        "received_quantity": item.received_quantity,
        "returned_quantity": item.returned_quantity,
        "outstanding_quantity": item.outstanding_quantity,
        "note": item.note,
    }


def _iso(value) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def render_transfer(transfer: StockTransfer) -> dict:
    return {
        "id": transfer.id,
        "transfer_number": transfer.transfer_number,
        "status": transfer.status,
        "is_open": transfer.is_open,
        "source_location_id": transfer.source_location_id,
        "source_location_name": transfer.source_location.name,
        "destination_location_id": transfer.destination_location_id,
        "destination_location_name": transfer.destination_location.name,
        "notes": transfer.notes,
        "sent_by": transfer.sent_by,
        "sent_at": _iso(transfer.sent_at),
        "received_by": transfer.received_by,
        "received_at": _iso(transfer.received_at),
        "cancelled_by": transfer.cancelled_by,
        "cancelled_at": _iso(transfer.cancelled_at),
        "total_quantity": transfer.total_quantity,
        "total_received": transfer.total_received,
        "total_returned": transfer.total_returned,
        "total_outstanding": transfer.total_outstanding,
        "items": [render_item(item) for item in transfer.items],
    }


def render_transfers(transfers: list[StockTransfer]) -> list[dict]:
    return [render_transfer(transfer) for transfer in transfers]


def render_inventory(
    *, generated_at: str, summary: dict, locations: list[dict], products: list[dict]
) -> dict:
    return {
        "generated_at": generated_at,
        "summary": summary,
        "locations": locations,
        "products": products,
    }
