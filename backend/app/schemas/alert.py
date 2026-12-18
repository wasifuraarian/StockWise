"""Alert response contracts (MVC View boundary)."""

from datetime import date, datetime
from app.schemas._common import OutputModel


class AlertOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    product_sku: str
    location_id: int
    location_name: str
    alert_type: str
    severity: str
    title: str
    message: str
    current_quantity: int | None = None
    threshold_quantity: int | None = None
    expiry_date: date | None = None
    days_remaining: int | None = None
    is_read: bool
    is_active: bool
    created_at: datetime | None = None
    resolved_at: datetime | None = None
