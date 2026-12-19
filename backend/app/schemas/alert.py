"""Alert, threshold and batch contracts (MVC View boundary)."""

from datetime import date, datetime

from pydantic import Field

from app.schemas._common import InputModel, OutputModel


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


# ------------------------------------------------------------ thresholds
class ThresholdSet(InputModel):
    """Set the minimum quantity of one product at one location."""

    location_id: int
    product_id: int
    min_quantity: int = Field(ge=0, le=10_000_000)


class ThresholdRow(OutputModel):
    """One product at one location: what is in stock and which minimum applies."""

    product_id: int
    sku: str
    name: str
    unit_symbol: str | None = None
    current_quantity: int
    default_threshold: int  # the product's reorder level
    min_quantity: int | None = None  # set for this location, or None
    effective_threshold: int
    is_custom: bool
    is_below: bool


# --------------------------------------------------------------- batches
class BatchCreate(InputModel):
    product_id: int
    location_id: int
    batch_number: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=0, le=10_000_000)
    expiry_date: date
    received_on: date | None = None


class BatchUpdate(InputModel):
    batch_number: str | None = Field(default=None, min_length=1, max_length=40)
    quantity: int | None = Field(default=None, ge=0, le=10_000_000)
    expiry_date: date | None = None
    received_on: date | None = None


class BatchOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    product_sku: str
    unit_symbol: str | None = None
    location_id: int
    location_name: str
    batch_number: str
    quantity: int
    expiry_date: date
    received_on: date | None = None
    days_to_expiry: int
    alert_days: int
    status: str
