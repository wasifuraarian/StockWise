"""Stock count & adjustment controller.

MVC role: Controller. Owned by Md. Wasifur Rahman - "Stock Count & Adjustment".

Workflow
--------
1. Staff count a location and submit the quantities they found.
2. Every count is compared with the system's recorded quantity at that location.
   No difference  -> the count is stored as MATCHED.
   A difference   -> the count is stored as PENDING and the stock is NOT changed.
3. The owner approves (stock is adjusted) or rejects (stock stays) each pending count.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import ensure_own_location
from app.core.product_helpers import lock_products
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.stock import APPROVED, MATCHED, PENDING, REJECTED, STATUSES, StockCount
from app.models.user import User
from app.schemas.stock import StockCountBatch, StockCountCreate
from app.views.stock_view import (
    render_batch,
    render_count,
    render_counts,
    render_levels,
    render_locations,
    render_summary,
)


class StockController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def summary(self) -> dict:
        """GET /api/stock/summary - the dashboard totals."""
        summary = Product.stock_summary(self.db)
        summary["counts_recorded"] = StockCount.count_all(self.db)
        summary["pending_approvals"] = StockCount.count_where(
            self.db, StockCount.status == PENDING
        )
        return render_summary(summary)

    def locations(self) -> list[dict]:
        """GET /api/stock/locations - warehouses and shop branches that can be counted."""
        return render_locations(Location.ensure_defaults(self.db))

    def levels(self, location_id: int, *, search: str | None = None) -> list[dict]:
        """GET /api/stock/levels - the system's recorded quantity of every product at a location."""
        location = self._location(location_id)
        products = Product.all(self.db, search=search)
        quantities = LocationStock.quantity_map(self.db, location, products)
        pending = StockCount.pending_product_ids(self.db, location.id)
        return render_levels(
            [
                {
                    "product_id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "unit_symbol": product.unit_symbol,
                    "system_quantity": quantities[product.id],
                    "has_pending": product.id in pending,
                }
                for product in products
            ]
        )

    def index(
        self,
        *,
        product_id: int | None = None,
        location_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """GET /api/stock/counts - the latest physical counts."""
        if status is not None:
            status = status.upper()
            if status not in STATUSES:
                raise ValidationError(f"Status must be one of: {', '.join(STATUSES)}")
        return render_counts(
            StockCount.recent(
                self.db,
                product_id=product_id,
                location_id=location_id,
                status=status,
                limit=limit,
            )
        )

    # ------------------------------------------------------------------ #
    # Record counts
    # ------------------------------------------------------------------ #
    def store(self, payload: StockCountCreate, user: User) -> dict:
        """POST /api/stock/counts - count one product at a location."""
        ensure_own_location(user, payload.location_id)
        location = self._location(payload.location_id)
        product = self._product(payload.product_id)
        # Serialize counts for the same product. The lock is held until commit, so
        # a concurrent request re-checks pending_exists after the first request finishes.
        lock_products(self.db, [product.id])
        self.db.refresh(product)
        record = self._record(location, product, payload.counted_quantity, payload.reason, user)
        self.db.commit()
        self.db.refresh(record)
        return render_count(record)

    def store_batch(self, payload: StockCountBatch, user: User) -> dict:
        """POST /api/stock/counts/batch - submit a whole count sheet for a location."""
        ensure_own_location(user, payload.location_id)
        location = self._location(payload.location_id)
        products = [self._product(line.product_id) for line in payload.lines]
        # Acquire locks in sorted order to avoid deadlocks when two count sheets
        # contain overlapping products in different orders.
        lock_products(self.db, [product.id for product in products])
        for product in products:
            self.db.refresh(product)

        records = []
        for line, product in zip(payload.lines, products):
            records.append(
                self._record(location, product, line.counted_quantity, payload.reason, user)
            )
        self.db.commit()
        for record in records:
            self.db.refresh(record)
        return render_batch(records)

    # ------------------------------------------------------------------ #
    # Owner approval
    # ------------------------------------------------------------------ #
    def approve(self, count_id: int, user: User, note: str | None = None) -> dict:
        """POST /api/stock/counts/{id}/approve - apply the adjustment to the stock level."""
        record = self._pending_count(count_id)
        product, location = record.product, record.location
        lock_products(self.db, [product.id])
        self.db.refresh(product)

        current = LocationStock.quantity_at(self.db, product, location)
        if current != record.system_quantity:
            raise ConflictError(
                f"Stock at {location.name} changed after this count: it was "
                f"{record.system_quantity} when counted and is now {current}. "
                "Reject this adjustment and count the product again."
            )
        if current + record.difference < 0:
            raise ConflictError(
                f"The adjustment would make stock at {location.name} negative (now {current}). "
                "Reject it and count the product again."
            )

        LocationStock.apply_delta(self.db, product, location, record.difference)
        self._finish(record, APPROVED, user, note)
        return render_count(record.save(self.db))

    def reject(self, count_id: int, user: User, note: str | None = None) -> dict:
        """POST /api/stock/counts/{id}/reject - keep the stock level as it is."""
        record = self._pending_count(count_id)
        if not note or len(note.strip()) < 3:
            raise ValidationError("Give a short reason for rejecting this adjustment.")
        self._finish(record, REJECTED, user, note)
        return render_count(record.save(self.db))

    # ------------------------------------------------------------------ #
    # Business rules / request helpers
    # ------------------------------------------------------------------ #
    def _record(
        self,
        location: Location,
        product: Product,
        counted: int,
        reason: str | None,
        user: User,
    ) -> StockCount:
        """Compare one counted quantity with the system and stage the record (no commit)."""
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' has been removed from the catalogue")
        if StockCount.pending_exists(self.db, product.id, location.id):
            raise ConflictError(
                f"'{product.name}' already has a count at {location.name} waiting for owner approval"
            )

        system_quantity = LocationStock.quantity_at(self.db, product, location)
        difference = counted - system_quantity
        record = StockCount(
            count_number=StockCount.next_number(self.db, StockCount.count_number, "SC"),
            product_id=product.id,
            location_id=location.id,
            system_quantity=system_quantity,
            counted_quantity=counted,
            difference=difference,
            reason=(reason or None),
            counted_by=user.full_name[:80],
            status=MATCHED if difference == 0 else PENDING,
        )
        self.db.add(record)
        # The session does not autoflush: flush now so the next number in a
        # batch is built after this one.
        self.db.flush()
        return record

    @staticmethod
    def _finish(record: StockCount, status: str, user: User, note: str | None) -> None:
        record.status = status
        record.reviewed_by = user.full_name[:80]
        record.reviewed_at = datetime.now()
        record.review_note = (note or "").strip() or None

    def _pending_count(self, count_id: int) -> StockCount:
        # Row lock: a second approve or reject waits, then sees the new status.
        self.db.execute(select(StockCount.id).where(StockCount.id == count_id).with_for_update()).all()
        self.db.expire_all()
        record = StockCount.find(self.db, count_id)
        if record is None:
            raise NotFoundError(f"Stock count #{count_id} was not found")
        if record.status != PENDING:
            raise ConflictError(f"{record.count_number} is already {record.status.lower()}")
        return record

    def _product(self, product_id: int) -> Product:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError(f"Product #{product_id} was not found")
        return product

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found")
        return location
