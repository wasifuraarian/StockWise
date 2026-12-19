"""Pydantic v2 helper schemas for Demand Forecasting & Reorder Suggestions."""

from pydantic import BaseModel, Field, field_validator


class ForecastParams(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    lookback_days: int = Field(default=30, ge=7, le=180)
    lead_time_days: int = Field(default=7, ge=1, le=90)
    safety_stock_days: int = Field(default=3, ge=0, le=60)
    urgency: str | None = None
    search: str | None = None
    only_reorder: bool = False


class ForecastRestockRequest(BaseModel):
    """One-click 'turn these suggestions into a restock order'.

    Quantities are NOT sent by the browser: the server recomputes the suggestion for
    each product at the same settings, so the order always matches the forecast.
    """

    location_id: int = Field(gt=0, description="Branch that will receive the goods.")
    source_location_id: int | None = Field(default=None, gt=0)
    product_ids: list[int] = Field(min_length=1, max_length=200)
    lookback_days: int | None = Field(default=None, ge=7, le=180)
    lead_time_days: int | None = Field(default=None, ge=1, le=90)
    safety_stock_days: int | None = Field(default=None, ge=0, le=60)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("product_ids")
    @classmethod
    def _unique_positive(cls, value: list[int]) -> list[int]:
        if any(pid <= 0 for pid in value):
            raise ValueError("Product ids must be positive.")
        if len(value) != len(set(value)):
            raise ValueError("The same product was selected more than once.")
        return value

    @field_validator("notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
