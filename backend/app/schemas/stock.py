"""Stock count contracts - Md. Wasifur Rahman."""

from datetime import datetime

from pydantic import Field, field_validator

from app.schemas._common import InputModel, OutputModel


class StockCountCreate(InputModel):
    """One product counted at one location. The counter is the signed-in user."""

    product_id: int
    location_id: int
    counted_quantity: int = Field(ge=0, le=10_000_000)
    reason: str | None = Field(default=None, max_length=255)


class StockCountLine(InputModel):
    product_id: int
    counted_quantity: int = Field(ge=0, le=10_000_000)


class StockCountBatch(InputModel):
    """A whole count sheet for one location."""

    location_id: int
    reason: str | None = Field(default=None, max_length=255)
    lines: list[StockCountLine] = Field(min_length=1, max_length=500)

    @field_validator("lines")
    @classmethod
    def _no_duplicates(cls, lines):
        ids = [line.product_id for line in lines]
        if len(ids) != len(set(ids)):
            raise ValueError("each product can appear only once in a count sheet")
        return lines


class StockCountReview(InputModel):
    note: str | None = Field(default=None, max_length=255)


class StockCountOut(OutputModel):
    id: int
    count_number: str
    product_id: int
    product_name: str
    sku: str
    location_id: int
    location_name: str
    system_quantity: int
    counted_quantity: int
    difference: int
    reason: str | None = None
    counted_by: str
    status: str
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    created_at: datetime | None = None


class StockCountBatchOut(OutputModel):
    recorded: list[StockCountOut]
    pending: int
    matched: int


class LocationOut(OutputModel):
    id: int
    name: str
    kind: str
    is_primary: bool


class StockLevelOut(OutputModel):
    """What the system believes is on the shelf of one location."""

    product_id: int
    name: str
    sku: str
    unit_symbol: str | None = None
    system_quantity: int
    has_pending: bool = False


class StockSummary(OutputModel):
    total_products: int
    low_stock: int
    out_of_stock: int
    total_units: int
    counts_recorded: int
    pending_approvals: int = 0
