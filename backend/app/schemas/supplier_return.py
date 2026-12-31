"""Returns to supplier contracts - Feature 20, Mehedi Hasan Somoy."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas._common import InputModel, OutputModel


class ReturnItemIn(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1_000_000)
    batch_id: int | None = Field(default=None, gt=0)


class ReturnCreate(InputModel):
    supplier_id: int = Field(gt=0)
    location_id: int = Field(gt=0)
    reason: Literal["DAMAGED", "EXPIRED"]
    notes: str | None = Field(default=None, max_length=2000)
    items: list[ReturnItemIn] = Field(min_length=1, max_length=100)


class ReturnItemOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    batch_id: int | None
    batch_number: str | None
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class ReturnOut(OutputModel):
    id: int
    return_number: str
    supplier_id: int
    supplier_name: str
    location_id: int
    location_name: str
    reason: str
    total_amount: Decimal
    total_quantity: int
    notes: str | None
    created_by: str | None
    returned_at: datetime
    items: list[ReturnItemOut]


class BatchOption(OutputModel):
    id: int
    batch_number: str
    quantity: int
    expiry_date: date
    expired: bool


class ReturnProductOption(OutputModel):
    product_id: int
    product_name: str
    sku: str
    unit_price: Decimal
    available: int
    batches: list[BatchOption]


class SupplierBrief(OutputModel):
    id: int
    name: str


class LocationBrief(OutputModel):
    id: int
    name: str
    kind: str


class ReturnLookups(OutputModel):
    suppliers: list[SupplierBrief]
    locations: list[LocationBrief]
