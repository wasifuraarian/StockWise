"""Restock order contracts - Md Moniruzzaman."""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas._common import InputModel, OutputModel

RestockStatus = Literal["PENDING", "APPROVED", "ORDERED", "RECEIVED", "CANCELLED"]


class RestockItemCreate(InputModel):
    product_id: int
    quantity: int = Field(gt=0)
    note: str | None = Field(default=None, max_length=255)


class RestockOrderCreate(InputModel):
    shop_name: str = Field(min_length=1, max_length=100)
    requested_by: str = Field(min_length=1, max_length=80)
    notes: str | None = None
    items: list[RestockItemCreate] = Field(min_length=1)


class RestockStatusUpdate(InputModel):
    status: RestockStatus

    @field_validator("status", mode="before")
    @classmethod
    def _upper(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class RestockItemOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    quantity: int
    note: str | None = None


class RestockOrderOut(OutputModel):
    id: int
    order_number: str
    shop_name: str
    requested_by: str
    status: str
    notes: str | None = None
    items: list[RestockItemOut]
    total_quantity: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
