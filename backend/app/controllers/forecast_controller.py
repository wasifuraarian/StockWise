"""Demand Forecasting & Reorder Suggestions controller (pure Python).

MVC role: Controller. Uses weighted moving-average daily sales velocity from
completed POS sales, factors in lead time, safety stock days, current location
or company stock, and committed incoming restock orders to recommend reorders.
"""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import math

from sqlalchemy.orm import Session

from app.core.config import settings
from app.controllers.restock_controller import RestockOrderController
from app.core.exceptions import NotFoundError, ValidationError
from app.core.product_helpers import (
    brand_name,
    category_name,
    location_qty_map,
    query_active_products,
    unit_symbol,
)
from app.models.location import Location
from app.models.product import Product
from app.models.restock import COMMITTED_RESTOCK_STATUSES, RestockItem, RestockOrder
from app.models.sale import Sale
from app.models.user import User
from app.schemas.forecast import ForecastRestockRequest
from app.schemas.restock import RestockItemCreate, RestockOrderCreate
from app.views.forecast_view import render_forecast_response

URGENCY_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "OK": 3, "NO_DATA": 4}

def incoming_units(order: RestockOrder, item: RestockItem, *, company_wide: bool) -> int:
    """Units this order line will still add to the stock being analysed.

    In the company-wide view a warehouse->shop transfer only matters once the goods have
    left the warehouse (dispatched but not yet received); before that the units are still
    inside the company total, so counting them again would double-count.
    """
    if company_wide and order.source_location_id is not None:
        return max(0, item.dispatched_quantity - item.received_quantity)
    return item.outstanding_quantity


def compute_product_forecast(
    *,
    daily_sold: list[int],
    dates: list[date],
    current_stock: int,
    reorder_level: int,
    incoming_committed: int,
    pending_requested: int,
    cost_price: Decimal,
    lead_time_days: int,
    safety_stock_days: int,
) -> dict:
    """Pure forecast math helper (unit-testable without a database)."""
    lookback_days = len(daily_sold)
    total_sold = sum(daily_sold)
    avg_all = total_sold / lookback_days if lookback_days > 0 else 0.0
    recent_window = daily_sold[-7:] if lookback_days >= 7 else daily_sold
    avg_recent = sum(recent_window) / len(recent_window) if recent_window else 0.0

    # Blend recent 7-day demand (60%) with full-window average (40%) when enough history exists.
    if lookback_days >= 14:
        velocity = 0.6 * avg_recent + 0.4 * avg_all
    else:
        velocity = avg_all

    # Trailing 7-day moving average series for SVG trend line.
    ma7_series: list[float] = []
    for idx in range(lookback_days):
        win_start = max(0, idx - 6)
        window = daily_sold[win_start : idx + 1]
        ma7_series.append(round(sum(window) / len(window), 2))

    # Compare trend: last 7d vs previous window.
    if lookback_days >= 14:
        prev_window = daily_sold[-14:-7]
        avg_prev = sum(prev_window) / len(prev_window) if prev_window else 0.0
        trend_pct = round(((avg_recent - avg_prev) / avg_prev) * 100.0, 1) if avg_prev > 0 else (100.0 if avg_recent > 0 else 0.0)
    else:
        trend_pct = 0.0

    effective_stock = current_stock + incoming_committed
    cover_window = lead_time_days + safety_stock_days
    forecast_next_30d = int(math.ceil(velocity * 30)) if velocity > 0 else 0

    if velocity > 0:
        days_of_cover = round(current_stock / velocity, 1)
        projected_stockout_date = (
            date.today() + timedelta(days=max(0, int(math.floor(current_stock / velocity))))
        ).isoformat()
        target_stock = max(int(math.ceil(velocity * cover_window)), reorder_level)
        suggested_reorder_qty = max(0, target_stock - effective_stock)
        basis = "VELOCITY"
    else:
        days_of_cover = None
        projected_stockout_date = None
        target_stock = reorder_level * 2 if reorder_level > 0 else 0
        suggested_reorder_qty = (
            max(0, target_stock - effective_stock) if current_stock <= reorder_level else 0
        )
        basis = "REORDER_LEVEL" if current_stock <= reorder_level else "NO_SALES"

    if current_stock <= 0:
        urgency = "CRITICAL"
    elif velocity > 0 and days_of_cover is not None and days_of_cover <= lead_time_days and suggested_reorder_qty > 0:
        urgency = "CRITICAL"
    elif velocity > 0 and days_of_cover is not None and days_of_cover <= cover_window and suggested_reorder_qty > 0:
        urgency = "HIGH"
    elif velocity == 0 and current_stock <= reorder_level and suggested_reorder_qty > 0:
        urgency = "HIGH"
    elif suggested_reorder_qty > 0:
        urgency = "MEDIUM"
    elif velocity > 0:
        urgency = "OK"
    else:
        urgency = "NO_DATA"

    est_cost = float((Decimal(str(cost_price)) * suggested_reorder_qty).quantize(Decimal("0.01")))
    return {
        "total_sold": total_sold,
        "avg_daily_all": round(avg_all, 2),
        "avg_daily_7d": round(avg_recent, 2),
        "daily_velocity": round(velocity, 2),
        "forecast_next_30d": forecast_next_30d,
        "trend_pct": trend_pct,
        "current_stock": current_stock,
        "incoming_committed": incoming_committed,
        "pending_requested": pending_requested,
        "effective_stock": effective_stock,
        "target_stock": target_stock,
        "days_of_cover": days_of_cover,
        "projected_stockout_date": projected_stockout_date,
        "suggested_reorder_qty": suggested_reorder_qty,
        "estimated_reorder_cost": est_cost,
        "urgency": urgency,
        "basis": basis,
        "series": [
            {
                "date": d.isoformat(),
                "sold": sold,
                "ma7": ma,
            }
            for d, sold, ma in zip(dates, daily_sold, ma7_series)
        ],
    }


class ForecastController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(
        self,
        *,
        location_id: int | None = None,
        lookback_days: int | None = None,
        lead_time_days: int | None = None,
        safety_stock_days: int | None = None,
        urgency: str | None = None,
        search: str | None = None,
        only_reorder: bool = False,
    ) -> dict:
        lookback = self._clamp(lookback_days or settings.forecast_lookback_days, 7, 180, "lookback_days")
        lead_time = self._clamp(lead_time_days or settings.forecast_lead_time_days, 1, 90, "lead_time_days")
        safety_days = self._clamp(
            settings.forecast_safety_stock_days if safety_stock_days is None else safety_stock_days,
            0,
            60,
            "safety_stock_days",
        )
        if urgency:
            urgency = urgency.upper()
            if urgency not in URGENCY_RANK:
                raise ValidationError(f"urgency must be one of: {', '.join(URGENCY_RANK)}")

        location: Location | None = None
        if location_id is not None:
            Location.ensure_defaults(self.db)
            location = Location.find(self.db, location_id)
            if location is None or not location.is_active:
                raise NotFoundError(f"Location #{location_id} was not found.")

        products = query_active_products(self.db, search=search)
        today = date.today()
        dates = [today - timedelta(days=i) for i in range(lookback - 1, -1, -1)]
        date_index = {d: idx for idx, d in enumerate(dates)}
        start_dt = datetime.combine(dates[0], time.min)

        # Aggregate completed sales per product per day.
        sales = Sale.completed_since(self.db, start_dt, location_id=location_id)
        buckets: dict[int, list[int]] = defaultdict(lambda: [0] * lookback)
        for sale in sales:
            sale_date = sale.created_at.date() if sale.created_at else today
            idx = date_index.get(sale_date)
            if idx is None:
                continue
            for item in sale.items:
                buckets[item.product_id][idx] += int(item.quantity)

        # Aggregate open restock quantities per product.
        open_orders = RestockOrder.open_orders(self.db, location_id=location_id)
        incoming_committed: dict[int, int] = defaultdict(int)
        pending_requested: dict[int, int] = defaultdict(int)
        company_wide = location is None
        for order in open_orders:
            for item in order.items:
                rem = incoming_units(order, item, company_wide=company_wide)
                if rem <= 0:
                    continue
                if order.status in COMMITTED_RESTOCK_STATUSES:
                    incoming_committed[item.product_id] += rem
                else:
                    pending_requested[item.product_id] += rem

        # Current stock map.
        if location is not None:
            stock_map = location_qty_map(self.db, location, products)
        else:
            stock_map = {p.id: p.stock_quantity for p in products}

        items: list[dict] = []
        for product in products:
            daily_sold = buckets.get(product.id, [0] * lookback)
            calc = compute_product_forecast(
                daily_sold=daily_sold,
                dates=dates,
                current_stock=stock_map.get(product.id, 0),
                reorder_level=product.reorder_level,
                incoming_committed=incoming_committed.get(product.id, 0),
                pending_requested=pending_requested.get(product.id, 0),
                cost_price=Decimal(str(product.cost_price)),
                lead_time_days=lead_time,
                safety_stock_days=safety_days,
            )
            row = {
                "product_id": product.id,
                "sku": product.sku,
                "name": product.name,
                "category_name": category_name(product),
                "brand_name": brand_name(product),
                "unit_symbol": unit_symbol(product),
                "cost_price": float(Decimal(str(product.cost_price)).quantize(Decimal("0.01"))),
                "selling_price": float(Decimal(str(product.selling_price)).quantize(Decimal("0.01"))),
                "reorder_level": product.reorder_level,
                **calc,
            }
            items.append(row)

        # Summary across ALL matched products before urgency/only_reorder filtering.
        cover_vals = [r["days_of_cover"] for r in items if r["days_of_cover"] is not None]
        summary = {
            "total_products": len(items),
            "critical_count": sum(1 for r in items if r["urgency"] == "CRITICAL"),
            "high_count": sum(1 for r in items if r["urgency"] == "HIGH"),
            "medium_count": sum(1 for r in items if r["urgency"] == "MEDIUM"),
            "ok_count": sum(1 for r in items if r["urgency"] == "OK"),
            "no_data_count": sum(1 for r in items if r["urgency"] == "NO_DATA"),
            "reorder_items_count": sum(1 for r in items if r["suggested_reorder_qty"] > 0),
            "total_suggested_units": sum(r["suggested_reorder_qty"] for r in items),
            "total_estimated_cost": round(sum(r["estimated_reorder_cost"] for r in items), 2),
            "avg_days_of_cover": round(sum(cover_vals) / len(cover_vals), 1) if cover_vals else None,
            "total_units_sold_window": sum(r["total_sold"] for r in items),
            "currency_symbol": settings.currency_symbol or "৳",
            "has_sales_data": len(sales) > 0,
        }

        if urgency:
            items = [r for r in items if r["urgency"] == urgency]
        if only_reorder:
            items = [r for r in items if r["suggested_reorder_qty"] > 0]

        items.sort(
            key=lambda r: (
                URGENCY_RANK.get(r["urgency"], 9),
                -r["suggested_reorder_qty"],
                -r["daily_velocity"],
                r["name"].lower(),
            )
        )

        return render_forecast_response(
            location=(
                {"id": location.id, "name": location.name, "kind": location.kind}
                if location
                else None
            ),
            parameters={
                "location_id": location_id,
                "lookback_days": lookback,
                "lead_time_days": lead_time,
                "safety_stock_days": safety_days,
                "sales_count_in_window": len(sales),
            },
            summary=summary,
            items=items,
        )

    def product_detail(
        self,
        product_id: int,
        *,
        location_id: int | None = None,
        lookback_days: int | None = None,
        lead_time_days: int | None = None,
        safety_stock_days: int | None = None,
    ) -> dict:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError(f"Product #{product_id} was not found.")
        result = self.index(
            location_id=location_id,
            lookback_days=lookback_days,
            lead_time_days=lead_time_days,
            safety_stock_days=safety_stock_days,
            search=product.sku,
        )
        for row in result["items"]:
            if row["product_id"] == product_id:
                return {
                    "location": result["location"],
                    "parameters": result["parameters"],
                    "product": row,
                }
        raise NotFoundError(f"Forecast for product #{product_id} was not found.")

    def create_restock_order(self, payload: ForecastRestockRequest, user: User) -> dict:
        """POST /api/forecast/restock-order - create a restock order from forecast suggestions.

        The quantities are recomputed here from the same forecast settings, so the order
        always matches what the page showed (and cannot be tampered with from the browser).
        """
        result = self.index(
            location_id=payload.location_id,
            lookback_days=payload.lookback_days,
            lead_time_days=payload.lead_time_days,
            safety_stock_days=payload.safety_stock_days,
        )
        params = result["parameters"]
        by_id = {row["product_id"]: row for row in result["items"]}

        lines: list[RestockItemCreate] = []
        skipped: list[str] = []
        for product_id in payload.product_ids:
            row = by_id.get(product_id)
            if row is None:
                raise NotFoundError(f"Product #{product_id} was not found or is inactive.")
            qty = int(row["suggested_reorder_qty"])
            if qty <= 0:
                skipped.append(row["name"])
                continue
            lines.append(
                RestockItemCreate(
                    product_id=product_id,
                    quantity=min(qty, 100000),
                    note=f"Forecast: {row['daily_velocity']}/day, cover {row['days_of_cover'] if row['days_of_cover'] is not None else '-'}d",
                )
            )
        if not lines:
            raise ValidationError("None of the selected products needs a reorder right now.")

        notes = payload.notes or (
            f"Created from Demand Forecast ({params['lookback_days']}d lookback, "
            f"{params['lead_time_days']}d lead time, {params['safety_stock_days']}d safety stock)."
        )
        order = RestockOrderController(self.db).store(
            RestockOrderCreate(
                location_id=payload.location_id,
                source_location_id=payload.source_location_id,
                notes=notes,
                items=lines,
            ),
            user,
        )
        return {"order": order, "skipped_products": skipped}

    @staticmethod
    def _clamp(value: int, low: int, high: int, label: str) -> int:
        if value < low or value > high:
            raise ValidationError(f"{label} must be between {low} and {high}.")
        return value
