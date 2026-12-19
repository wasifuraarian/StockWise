"""Pydantic v2 request schemas for Shop Restock Orders.

Backwards-compatible with existing payloads (shop_name, requested_by, items)
while supporting location linking, partial approval, dispatch, and receipt.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

RestockStatus = Literal[
    "PENDING",
    "APPROVED",
    "ORDERED",
    "DISPATCHED",
    "PARTIALLY_RECEIVED",
    "RECEIVED",
    "CANCELLED",
]


class RestockItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100000)
    note: str | None = Field(default=None, max_length=255)


class RestockOrderCreate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    source_location_id: int | None = Field(default=None, gt=0)
    shop_name: str | None = Field(default=None, max_length=100)
    requested_by: str | None = Field(default=None, max_length=80)
    expected_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)
    items: list[RestockItemCreate] = Field(min_length=1)

    @field_validator("shop_name", "requested_by", "notes")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class RestockStatusUpdate(BaseModel):
    status: RestockStatus


class RestockItemQty(BaseModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=100000)


def _unique_item_ids(items: list[RestockItemQty] | None) -> list[RestockItemQty] | None:
    if items is None:
        return None
    ids = [entry.item_id for entry in items]
    if len(ids) != len(set(ids)):
        raise ValueError("The same order line appears more than once.")
    return items


class RestockApproveRequest(BaseModel):
    items: list[RestockItemQty] | None = None
    source_location_id: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=1000)

    _check_items = field_validator("items")(_unique_item_ids)


class RestockDispatchRequest(BaseModel):
    items: list[RestockItemQty] | None = None
    source_location_id: int | None = Field(default=None, gt=0)
    create_shipment: bool = False
    shipment_weight_kg: int | None = Field(default=None, gt=0, le=50000)
    notes: str | None = Field(default=None, max_length=1000)

    _check_items = field_validator("items")(_unique_item_ids)


class RestockReceiveRequest(BaseModel):
    items: list[RestockItemQty] | None = None
    close_short: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    _check_items = field_validator("items")(_unique_item_ids)
