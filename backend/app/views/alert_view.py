"""Alert response rendering (MVC View)."""

from app.models.alert import Alert
from app.schemas.alert import AlertOut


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
