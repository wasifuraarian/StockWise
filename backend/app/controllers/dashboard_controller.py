"""Supply Chain Dashboard controller (MVC: Controller).

Everything here is read-only. One call builds the four things the dashboard shows:

* stock value by location (cost and retail value of what each location holds)
* average order delivery time (restock orders, purchase orders and shipments)
* best-selling and slow-moving products (from completed POS sales)
* supplier on-time delivery performance (from goods receipts)

Averages are worked out in Python from plain timestamps, so the same code runs on
MySQL and SQLite and never depends on database-specific date functions.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.catalog import Supplier
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.purchase_order import GoodsReceipt, PurchaseOrder
from app.models.restock import RestockOrder
from app.models.sale import Sale, SaleItem
from app.models.shipment import Shipment, ShipmentEvent
from app.views.dashboard_view import render_supply_chain

OPEN_PO_STATUSES = ("SENT", "PARTIALLY_RECEIVED")
RANKING_SIZE = 5
SUPPLIER_LIMIT = 8


def _money(value) -> float:
    return round(float(value or 0), 2)


def _hours(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    hours = (end - start).total_seconds() / 3600
    return hours if hours >= 0 else None


def _average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _pct(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 1) if whole else None


class SupplyChainController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    def overview(self, *, days: int = 90, location_id: int | None = None) -> dict:
        """GET /api/dashboard/supply-chain"""
        locations = Location.ensure_defaults(self.db)
        selected = None
        if location_id is not None:
            selected = next((loc for loc in locations if loc.id == location_id), None)
            if selected is None:
                raise NotFoundError(f"Location #{location_id} was not found.")

        since = datetime.now() - timedelta(days=days)
        products = Product.all(self.db)

        stock_rows = self._stock_by_location(locations, products)
        sold = self._units_sold(since, location_id)
        stock_map = self._stock_map(products, selected)
        best, slow = self._rankings(products, sold, stock_map)
        delivery = self._delivery_times(since, location_id)
        suppliers, on_time_overall = self._suppliers(since)

        focus = next((r for r in stock_rows if r["location_id"] == location_id), None)
        totals = {
            "cost": sum(r["cost_value"] for r in stock_rows),
            "retail": sum(r["retail_value"] for r in stock_rows),
            "units": sum(r["units"] for r in stock_rows),
        }
        units_sold = sum(units for units, _ in sold.values())
        revenue = sum(rev for _, rev in sold.values())

        return render_supply_chain(
            period={
                "days": days,
                "since": since.isoformat(timespec="seconds"),
                "location_id": location_id,
                "location_name": selected.name if selected else None,
            },
            kpis={
                "stock_value_cost": _money(focus["cost_value"] if focus else totals["cost"]),
                "stock_value_retail": _money(focus["retail_value"] if focus else totals["retail"]),
                "units_on_hand": int(focus["units"] if focus else totals["units"]),
                "avg_restock_hours": delivery["restock"]["avg_hours"],
                "supplier_on_time_pct": on_time_overall,
                "units_sold": int(units_sold),
                "revenue": _money(revenue),
            },
            stock_by_location=[
                {**row, "share_pct": _pct(row["cost_value"], totals["cost"]) or 0.0}
                for row in stock_rows
            ],
            delivery_times=delivery,
            best_sellers=best,
            slow_movers=slow,
            suppliers=suppliers,
        )

    # ------------------------------------------------------------------ #
    # Stock value
    # ------------------------------------------------------------------ #
    def _stock_by_location(self, locations: list[Location], products: list[Product]) -> list[dict]:
        rows = []
        for location in locations:
            if not location.is_active:
                continue
            quantities = LocationStock.quantity_map(self.db, location, products)
            cost = Decimal(0)
            retail = Decimal(0)
            units = 0
            skus = 0
            for product in products:
                qty = quantities.get(product.id, 0)
                if qty <= 0:
                    continue
                units += qty
                skus += 1
                cost += Decimal(product.cost_price or 0) * qty
                retail += Decimal(product.selling_price or 0) * qty
            rows.append(
                {
                    "location_id": location.id,
                    "name": location.name,
                    "kind": location.kind,
                    "units": units,
                    "skus": skus,
                    "cost_value": _money(cost),
                    "retail_value": _money(retail),
                }
            )
        return rows

    def _stock_map(self, products: list[Product], location: Location | None) -> dict[int, int]:
        if location is None:
            return {p.id: max(0, p.stock_quantity) for p in products}
        return LocationStock.quantity_map(self.db, location, products)

    # ------------------------------------------------------------------ #
    # Best-selling and slow-moving products
    # ------------------------------------------------------------------ #
    def _units_sold(self, since: datetime, location_id: int | None) -> dict[int, tuple[int, float]]:
        statement = (
            select(
                SaleItem.product_id,
                func.coalesce(func.sum(SaleItem.quantity), 0),
                func.coalesce(func.sum(SaleItem.line_total), 0),
            )
            .join(Sale, Sale.id == SaleItem.sale_id)
            .where(Sale.status == "COMPLETED", Sale.created_at >= since)
            .group_by(SaleItem.product_id)
        )
        if location_id is not None:
            statement = statement.where(Sale.location_id == location_id)
        return {
            product_id: (int(units), _money(revenue))
            for product_id, units, revenue in self.db.execute(statement).all()
        }

    @staticmethod
    def _rankings(
        products: list[Product],
        sold: dict[int, tuple[int, float]],
        stock_map: dict[int, int],
    ) -> tuple[list[dict], list[dict]]:
        def row(product: Product) -> dict:
            units, revenue = sold.get(product.id, (0, 0.0))
            on_hand = stock_map.get(product.id, 0)
            return {
                "product_id": product.id,
                "name": product.name,
                "sku": product.sku,
                "unit_symbol": product.unit_symbol,
                "units_sold": units,
                "revenue": revenue,
                "on_hand": on_hand,
                "stock_value": _money(Decimal(product.cost_price or 0) * on_hand),
            }

        rows = [row(p) for p in products]
        best = sorted(
            (r for r in rows if r["units_sold"] > 0),
            key=lambda r: (-r["units_sold"], -r["revenue"], r["name"]),
        )[:RANKING_SIZE]
        best_ids = {r["product_id"] for r in best}
        slow = sorted(
            (r for r in rows if r["on_hand"] > 0 and r["product_id"] not in best_ids),
            key=lambda r: (r["units_sold"], -r["stock_value"], r["name"]),
        )[:RANKING_SIZE]
        return best, slow

    # ------------------------------------------------------------------ #
    # Average order delivery time
    # ------------------------------------------------------------------ #
    def _delivery_times(self, since: datetime, location_id: int | None) -> dict:
        return {
            "restock": self._restock_times(since, location_id),
            "purchase_orders": self._purchase_order_times(since, location_id),
            "shipments": self._shipment_times(since, location_id),
        }

    def _restock_times(self, since: datetime, location_id: int | None) -> dict:
        statement = select(RestockOrder).where(
            RestockOrder.received_at.is_not(None), RestockOrder.received_at >= since
        )
        if location_id is not None:
            statement = statement.where(RestockOrder.location_id == location_id)
        orders = self.db.scalars(statement).unique().all()
        total = [h for o in orders if (h := _hours(o.created_at, o.received_at)) is not None]
        approval = [h for o in orders if (h := _hours(o.created_at, o.approved_at)) is not None]
        transit = [h for o in orders if (h := _hours(o.dispatched_at, o.received_at)) is not None]
        return {
            "label": "Shop restock orders",
            "detail": "Order placed to goods received",
            "count": len(total),
            "avg_hours": _average(total),
            "approval_hours": _average(approval),
            "transit_hours": _average(transit),
        }

    def _purchase_order_times(self, since: datetime, location_id: int | None) -> dict:
        statement = select(PurchaseOrder).where(
            PurchaseOrder.received_at.is_not(None),
            PurchaseOrder.received_at >= since,
            PurchaseOrder.sent_at.is_not(None),
        )
        if location_id is not None:
            statement = statement.where(PurchaseOrder.location_id == location_id)
        orders = self.db.scalars(statement).unique().all()
        times = [h for o in orders if (h := _hours(o.sent_at, o.received_at)) is not None]
        return {
            "label": "Supplier purchase orders",
            "detail": "Order sent to fully received",
            "count": len(times),
            "avg_hours": _average(times),
        }

    def _shipment_times(self, since: datetime, location_id: int | None) -> dict:
        delivered = self.db.execute(
            select(ShipmentEvent.shipment_id, ShipmentEvent.created_at).where(
                ShipmentEvent.status == "DELIVERED", ShipmentEvent.created_at >= since
            )
        ).all()
        shipment_ids = [shipment_id for shipment_id, _ in delivered]
        times: list[float] = []
        if shipment_ids:
            if location_id is not None:
                shipment_ids = list(
                    self.db.scalars(
                        select(Shipment.id).where(
                            Shipment.id.in_(shipment_ids),
                            Shipment.destination_location_id == location_id,
                        )
                    ).all()
                )
            packed = {
                shipment_id: created
                for shipment_id, created in self.db.execute(
                    select(ShipmentEvent.shipment_id, func.min(ShipmentEvent.created_at))
                    .where(
                        ShipmentEvent.status == "PACKED",
                        ShipmentEvent.shipment_id.in_(shipment_ids or [0]),
                    )
                    .group_by(ShipmentEvent.shipment_id)
                ).all()
            }
            for shipment_id, delivered_at in delivered:
                if (h := _hours(packed.get(shipment_id), delivered_at)) is not None:
                    times.append(h)
        return {
            "label": "Shipments",
            "detail": "Packed to delivered",
            "count": len(times),
            "avg_hours": _average(times),
        }

    # ------------------------------------------------------------------ #
    # Supplier on-time delivery performance
    # ------------------------------------------------------------------ #
    def _suppliers(self, since: datetime) -> tuple[list[dict], float | None]:
        receipts = self.db.execute(
            select(PurchaseOrder.supplier_id, GoodsReceipt.on_time)
            .join(PurchaseOrder, PurchaseOrder.id == GoodsReceipt.order_id)
            .where(
                GoodsReceipt.received_at >= since,
                PurchaseOrder.expected_date.is_not(None),
            )
        ).all()
        window: dict[int, list[int]] = defaultdict(lambda: [0, 0])  # supplier -> [deliveries, on time]
        for supplier_id, on_time in receipts:
            window[supplier_id][0] += 1
            window[supplier_id][1] += 1 if on_time else 0

        today = date.today()
        open_orders = self.db.scalars(
            select(PurchaseOrder).where(PurchaseOrder.status.in_(OPEN_PO_STATUSES))
        ).unique().all()
        open_count: dict[int, int] = defaultdict(int)
        overdue_count: dict[int, int] = defaultdict(int)
        for order in open_orders:
            open_count[order.supplier_id] += 1
            if order.expected_date is not None and order.expected_date < today:
                overdue_count[order.supplier_id] += 1

        rows = []
        for supplier in self.db.scalars(select(Supplier).order_by(Supplier.name)).unique().all():
            if not supplier.is_active:
                continue
            deliveries, on_time = window.get(supplier.id, [0, 0])
            if not (deliveries or supplier.total_deliveries or open_count.get(supplier.id)):
                continue
            rows.append(
                {
                    "supplier_id": supplier.id,
                    "name": supplier.name,
                    "deliveries": deliveries,
                    "on_time": on_time,
                    "late": deliveries - on_time,
                    "on_time_pct": _pct(on_time, deliveries),
                    "lifetime_deliveries": supplier.total_deliveries,
                    "lifetime_on_time_pct": _pct(
                        supplier.on_time_deliveries, supplier.total_deliveries
                    ),
                    "rating": supplier.rating,
                    "open_orders": open_count.get(supplier.id, 0),
                    "overdue_orders": overdue_count.get(supplier.id, 0),
                }
            )
        rows.sort(key=lambda r: (-r["deliveries"], -r["lifetime_deliveries"], r["name"]))

        total = sum(d for d, _ in window.values())
        on_time_total = sum(o for _, o in window.values())
        return rows[:SUPPLIER_LIMIT], _pct(on_time_total, total)
