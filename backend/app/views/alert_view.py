"""Alert response rendering (MVC View)."""

from app.models.alert import Alert, StockBatch
from app.schemas.alert import AlertOut, BatchOut, ThresholdRow


def render_alert(alert: Alert) -> dict:
    return AlertOut(
        id=alert.id,
        product_id=alert.product_id,
        product_name=alert.product.name,
        product_sku=alert.product.sku,
        location_id=alert.location_id,
        location_name=alert.location.name,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        current_quantity=alert.current_quantity,
        threshold_quantity=alert.threshold_quantity,
        expiry_date=alert.expiry_date,
        days_remaining=alert.days_remaining,
        is_read=alert.is_read,
        is_active=alert.is_active,
        created_at=alert.created_at,
        resolved_at=alert.resolved_at,
    ).model_dump(mode="json")


def render_alerts(alerts: list[Alert]) -> list[dict]:
    return [render_alert(alert) for alert in alerts]


# ------------------------------------------------------------ thresholds
def render_threshold_rows(rows: list[dict]) -> list[dict]:
    return [ThresholdRow(**row).model_dump(mode="json") for row in rows]


def render_threshold_row(row: dict) -> dict:
    return ThresholdRow(**row).model_dump(mode="json")


# --------------------------------------------------------------- batches
def render_batch(batch: StockBatch) -> dict:
    return BatchOut(
        id=batch.id,
        product_id=batch.product_id,
        product_name=batch.product.name,
        product_sku=batch.product.sku,
        unit_symbol=batch.product.unit_symbol,
        location_id=batch.location_id,
        location_name=batch.location.name,
        batch_number=batch.batch_number,
        quantity=batch.quantity,
        expiry_date=batch.expiry_date,
        received_on=batch.received_on,
        days_to_expiry=batch.days_to_expiry,
        alert_days=batch.product.expiry_alert_days,
        status=batch.status,
    ).model_dump(mode="json")


def render_batches(batches: list[StockBatch]) -> list[dict]:
    return [render_batch(batch) for batch in batches]
