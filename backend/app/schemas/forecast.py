"""Pydantic v2 helper schemas for Demand Forecasting & Reorder Suggestions."""

from pydantic import BaseModel, Field


class ForecastParams(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    lookback_days: int = Field(default=30, ge=7, le=180)
    lead_time_days: int = Field(default=7, ge=1, le=90)
    safety_stock_days: int = Field(default=3, ge=0, le=60)
    urgency: str | None = None
    search: str | None = None
    only_reorder: bool = False
