"""Stock count & adjustment controller.

MVC role: Controller. Owned by Md. Wasifur Rahman - "Stock Count & Adjustment".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.product import Product
from app.models.stock import StockCount
from app.schemas.stock import StockCountCreate
from app.views.stock_view import render_count, render_counts, render_summary


class StockController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def summary(self) -> dict:
        """GET /api/stock/summary - the dashboard totals."""
        summary = Product.stock_summary(self.db)
        summary["counts_recorded"] = StockCount.count_all(self.db)
        return render_summary(summary)

    def index(self, *, product_id: int | None = None, limit: int = 50) -> list[dict]:
        """GET /api/stock/counts - the latest physical counts."""
        return render_counts(
            StockCount.recent(self.db, product_id=product_id, limit=limit)
        )

    def store(self, payload: StockCountCreate) -> dict:
        """POST /api/stock/counts - record a count and correct the stock level."""
        product = Product.find(self.db, payload.product_id)
        if product is None:
            raise NotFoundError(f"Product #{payload.product_id} was not found")
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' is inactive")

        system_quantity = product.stock_quantity
        record = StockCount(
            count_number=StockCount.next_number(
                self.db, StockCount.count_number, "SC"
            ),
            product_id=product.id,
            system_quantity=system_quantity,
            counted_quantity=payload.counted_quantity,
            difference=payload.counted_quantity - system_quantity,
            reason=payload.reason,
            counted_by=payload.counted_by,
        )
        product.set_stock(payload.counted_quantity)
        return render_count(record.save(self.db))
