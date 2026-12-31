"""Cross-location inventory controller (MVC: Controller): one view of every location.

Read-only. For each product it reports what every warehouse and shop holds right now,
plus the units that are on the road - stock transfers that have not been confirmed yet
and warehouse restock deliveries that the shop has not confirmed yet.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationError
from app.core.product_helpers import query_active_products
from app.models.alert import StockThreshold
from app.models.location import Location, LocationStock
from app.models.restock import RestockItem, RestockOrder
from app.models.transfer import OPEN_TRANSFER_STATUSES, StockTransfer
from app.views.transfer_view import render_inventory

FILTERS = ("low", "out", "in_transit")
RESTOCK_IN_TRANSIT = ("DISPATCHED", "PARTIALLY_RECEIVED")


class InventoryController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def overview(
        self, *, search: str | None = None, only: str | None = None, limit: int = 500
    ) -> dict:
        """GET /api/inventory/overview"""
        if only is not None and only not in FILTERS:
            raise ValidationError(f"Filter must be one of: {', '.join(FILTERS)}")

        locations = [loc for loc in Location.ensure_defaults(self.db) if loc.is_active]
        products = query_active_products(self.db, search)
        quantities = {
            loc.id: LocationStock.quantity_map(self.db, loc, products) for loc in locations
        }
        incoming = self._incoming()
        thresholds = StockThreshold.lookup(self.db)

        rows: list[dict] = []
        for product in products:
            cells = []
            on_hand = 0
            on_road = 0
            for loc in locations:
                qty = quantities[loc.id].get(product.id, 0)
                coming = incoming.get((product.id, loc.id), 0)
                custom_minimum = thresholds.get((product.id, loc.id))
                minimum = (
                    custom_minimum
                    if custom_minimum is not None
                    else (product.reorder_level or 0)
                )
                on_hand += qty
                on_road += coming
                cells.append(
                    {
                        "location_id": loc.id,
                        "quantity": qty,
                        "incoming": coming,
                        "minimum": minimum,
                        "is_custom_minimum": custom_minimum is not None,
                        "below_minimum": qty <= minimum,
                    }
                )
            # A product can be low at one branch even when company-wide stock is high.
            status = (
                "OUT"
                if on_hand <= 0
                else "LOW"
                if any(cell["below_minimum"] for cell in cells)
                else "OK"
            )
            rows.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "unit_symbol": product.unit_symbol,
                    "reorder_level": product.reorder_level,
                    "on_hand": on_hand,
                    "in_transit": on_road,
                    "total": on_hand + on_road,
                    "status": status,
                    "cells": cells,
                }
            )

        if only == "low":
            rows = [r for r in rows if r["status"] in ("LOW", "OUT")]
        elif only == "out":
            rows = [r for r in rows if r["status"] == "OUT"]
        elif only == "in_transit":
            rows = [r for r in rows if r["in_transit"] > 0]

        location_rows = []
        for loc in locations:
            units = sum(quantities[loc.id].values())
            location_rows.append(
                {
                    "id": loc.id,
                    "name": loc.name,
                    "kind": loc.kind,
                    "is_primary": loc.is_primary,
                    "units": units,
                    "skus": sum(1 for qty in quantities[loc.id].values() if qty > 0),
                    "incoming": sum(n for (_, lid), n in incoming.items() if lid == loc.id),
                }
            )

        open_transfers = StockTransfer.count_where(
            self.db, StockTransfer.status.in_(OPEN_TRANSFER_STATUSES)
        )
        restock_deliveries = RestockOrder.count_where(
            self.db, RestockOrder.status.in_(RESTOCK_IN_TRANSIT), RestockOrder.source_location_id.is_not(None)
        )
        return render_inventory(
            generated_at=datetime.now().isoformat(timespec="seconds"),
            summary={
                "products": len(products),
                "units_on_hand": sum(loc["units"] for loc in location_rows),
                "units_in_transit": sum(loc["incoming"] for loc in location_rows),
                "open_transfers": open_transfers,
                "restock_deliveries": restock_deliveries,
                "low_stock": sum(1 for r in rows if r["status"] == "LOW") if only is None else None,
                "out_of_stock": sum(1 for r in rows if r["status"] == "OUT") if only is None else None,
            },
            locations=location_rows,
            products=rows[:limit],
        )

    # ------------------------------------------------------------------ #
    def _incoming(self) -> dict[tuple[int, int], int]:
        """(product id, destination location id) -> units on the road from transfers and restocks."""
        incoming = dict(StockTransfer.incoming_units(self.db))
        rows = self.db.execute(
            select(
                RestockItem.product_id,
                RestockOrder.location_id,
                RestockItem.dispatched_quantity,
                RestockItem.received_quantity,
            )
            .join(RestockOrder, RestockOrder.id == RestockItem.order_id)
            .where(
                RestockOrder.status.in_(RESTOCK_IN_TRANSIT),
                RestockOrder.source_location_id.is_not(None),
                RestockOrder.location_id.is_not(None),
            )
        ).all()
        for product_id, location_id, dispatched, received in rows:
            outstanding = max(0, dispatched - received)
            if outstanding:
                key = (product_id, location_id)
                incoming[key] = incoming.get(key, 0) + outstanding
        return incoming
