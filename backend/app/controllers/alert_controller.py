"""Low-stock and expiry alert business rules (MVC Controller).

Three controllers share this file:

* AlertController     - the notification inbox (list, summary, mark read)
* ThresholdController - minimum quantities for a product at one location
* BatchController     - batches of expiry-tracked products and their expiry dates

Alerts are never typed in. Alert.synchronize() compares the stock with the thresholds and
batches and keeps the alerts table in step, so every change here ends with a synchronize.
"""

import logging

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import ensure_own_location
from app.models.alert import Alert, StockBatch, StockThreshold
from app.models.batch_moves import trim_batches
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.schemas.alert import BatchCreate, BatchUpdate, ThresholdSet
from app.views.alert_view import (
    render_alerts,
    render_batch,
    render_batches,
    render_threshold_row,
    render_threshold_rows,
)

logger = logging.getLogger(__name__)

ALERT_TYPES = ("LOW_STOCK", "OUT_OF_STOCK", "EXPIRING", "EXPIRED")
BATCH_STATUSES = ("OK", "EXPIRING", "EXPIRED", "EMPTY")


def _sync(db: Session) -> None:
    """Refresh the alerts after a change; a failure here must never undo the change itself."""
    try:
        Alert.synchronize(db)
    except Exception:
        db.rollback()
        logger.exception("Alert synchronization failed after an inventory change")


class AlertController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, *, alert_type: str | None = None, unread_only: bool = False,
              include_resolved: bool = False) -> list[dict]:
        if alert_type and alert_type not in ALERT_TYPES:
            raise ValidationError(f"alert_type must be one of: {', '.join(ALERT_TYPES)}")
        return render_alerts(Alert.listing(self.db, alert_type=alert_type,
                                           unread_only=unread_only,
                                           include_resolved=include_resolved))

    def overview(self) -> dict:
        Alert.synchronize(self.db)
        return Alert.summary(self.db)

    def mark_read(self, alert_id: int) -> dict:
        alert = Alert.find(self.db, alert_id)
        if alert is None:
            raise NotFoundError(f"Alert #{alert_id} was not found")
        alert.update(self.db, {"is_read": True})
        return render_alerts([alert])[0]

    def mark_all_read(self) -> dict:
        Alert.synchronize(self.db)
        for alert in Alert.listing(self.db, unread_only=True):
            alert.is_read = True
        self.db.commit()
        return Alert.summary(self.db)


# ====================================================================== #
# Thresholds
# ====================================================================== #
class ThresholdController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, location_id: int) -> list[dict]:
        """Every active product at one location, with the minimum that applies to it."""
        location = self._location(location_id)
        products = Product.all(self.db)
        quantities = LocationStock.quantity_map(self.db, location, products)
        custom = {row.product_id: row.min_quantity for row in StockThreshold.for_location(self.db, location.id)}
        return render_threshold_rows([self._row(p, quantities[p.id], custom.get(p.id)) for p in products])

    def upsert(self, payload: ThresholdSet) -> dict:
        location = self._location(payload.location_id)
        product = self._product(payload.product_id)
        row = StockThreshold.find_row(self.db, location.id, product.id)
        if row is None:
            StockThreshold(
                location_id=location.id, product_id=product.id, min_quantity=payload.min_quantity
            ).save(self.db)
        else:
            row.update(self.db, {"min_quantity": payload.min_quantity})
        _sync(self.db)
        quantity = LocationStock.quantity_at(self.db, product, location)
        return render_threshold_row(self._row(product, quantity, payload.min_quantity))

    def clear(self, location_id: int, product_id: int) -> dict:
        """Go back to the product's reorder level for this location."""
        location = self._location(location_id)
        product = self._product(product_id)
        row = StockThreshold.find_row(self.db, location.id, product.id)
        if row is not None:
            row.delete(self.db)
        _sync(self.db)
        quantity = LocationStock.quantity_at(self.db, product, location)
        return render_threshold_row(self._row(product, quantity, None))

    @staticmethod
    def _row(product: Product, quantity: int, custom: int | None) -> dict:
        effective = custom if custom is not None else product.reorder_level
        return {
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "unit_symbol": product.unit_symbol,
            "current_quantity": quantity,
            "default_threshold": product.reorder_level,
            "min_quantity": custom,
            "effective_threshold": effective,
            "is_custom": custom is not None,
            "is_below": quantity <= effective,
        }

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError("Location was not found")
        return location

    def _product(self, product_id: int) -> Product:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError("Product was not found")
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' is inactive")
        return product


# ====================================================================== #
# Batches
# ====================================================================== #
class BatchController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, *, product_id: int | None = None, location_id: int | None = None,
              status: str | None = None) -> list[dict]:
        """Batches, the ones expiring first at the top. Empty batches are hidden unless asked for."""
        if status and status.upper() not in BATCH_STATUSES:
            raise ValidationError(f"status must be one of: {', '.join(BATCH_STATUSES)}")
        batches = StockBatch.listing(self.db, product_id=product_id, location_id=location_id)
        if status:
            batches = [batch for batch in batches if batch.status == status.upper()]
        else:
            batches = [batch for batch in batches if batch.status != "EMPTY"]
        return render_batches(batches)

    def store(self, payload: BatchCreate, user=None) -> dict:
        ensure_own_location(user, payload.location_id)
        product = self._product(payload.product_id)
        location = self._location(payload.location_id)
        if StockBatch.number_exists(self.db, product.id, location.id, payload.batch_number):
            raise ConflictError(
                f"Batch '{payload.batch_number}' of {product.name} already exists at {location.name}"
            )
        self._check_dates(payload.received_on, payload.expiry_date)
        self._check_quantity(product, location, payload.quantity)
        batch = StockBatch(**payload.model_dump()).save(self.db)
        _sync(self.db)
        return render_batch(batch)

    def update(self, batch_id: int, payload: BatchUpdate, user=None) -> dict:
        batch = self._batch(batch_id)
        ensure_own_location(user, batch.location_id)
        data = payload.model_dump(exclude_unset=True)
        if "batch_number" in data and StockBatch.number_exists(
            self.db, batch.product_id, batch.location_id, data["batch_number"], exclude_id=batch.id
        ):
            raise ConflictError(f"Batch '{data['batch_number']}' already exists for this product here")
        self._check_dates(data.get("received_on", batch.received_on), data.get("expiry_date", batch.expiry_date))
        if "quantity" in data:
            self._check_quantity(batch.product, batch.location, data["quantity"], batch.id)
        batch.update(self.db, data)
        _sync(self.db)
        return render_batch(batch)

    def destroy(self, batch_id: int, user=None) -> None:
        batch = self._batch(batch_id)
        ensure_own_location(user, batch.location_id)
        if batch.quantity > 0:
            raise ConflictError(
                f"Batch '{batch.batch_number}' still has {batch.quantity} unit(s). "
                "Record the stock movement or set the batch quantity to zero before deleting it."
            )
        batch.delete(self.db)
        _sync(self.db)

    # ------------------------------------------------------------------ #
    def _batch(self, batch_id: int) -> StockBatch:
        batch = StockBatch.find(self.db, batch_id)
        if batch is None:
            raise NotFoundError(f"Batch #{batch_id} was not found")
        return batch

    def _product(self, product_id: int) -> Product:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError("Product was not found")
        if not product.is_active:
            raise ConflictError(f"Product '{product.name}' is inactive")
        if not product.track_expiry:
            raise ValidationError(
                f"Turn on expiry tracking for '{product.name}' in the product catalogue first."
            )
        return product

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError("Location was not found")
        return location

    @staticmethod
    def _check_dates(received_on, expiry_date) -> None:
        if received_on is not None and received_on > expiry_date:
            raise ValidationError("A batch cannot be received after its expiry date.")

    def _check_quantity(
        self, product: Product, location: Location, quantity: int, exclude_id: int | None = None
    ) -> None:
        """All batches together cannot hold more than the stock recorded at the location."""
        recorded = LocationStock.quantity_at(self.db, product, location)
        trim_batches(self.db, product.id, location.id, recorded)
        others = sum(
            batch.quantity
            for batch in StockBatch.listing(self.db, product_id=product.id, location_id=location.id)
            if batch.id != exclude_id
        )
        if others + quantity > recorded:
            raise ConflictError(
                f"{location.name} has only {recorded} of {product.name} recorded, "
                f"and {others} are already in other batches, so a batch of {quantity} is not possible."
            )
