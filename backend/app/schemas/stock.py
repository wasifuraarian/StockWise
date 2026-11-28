"""Stock count contracts - Md. Wasifur Rahman."""

from datetime import datetime

from pydantic import Field

from app.schemas._common import InputModel, OutputModel


class StockCountCreate(InputModel):
    product_id: int
    counted_quantity: int = Field(ge=0)
    counted_by: str = Field(min_length=1, max_length=80)
    reason: str | None = Field(default=None, max_length=255)


class StockCountOut(OutputModel):
    id: int
    count_number: str
    product_id: int
    product_name: str
    sku: str
    system_quantity: int
    counted_quantity: int
    difference: int
    reason: str | None = None
    counted_by: str
    created_at: datetime | None = None


class StockSummary(OutputModel):
    total_products: int
    low_stock: int
    out_of_stock: int
    total_units: int
    counts_recorded: int
