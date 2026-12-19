"""Purchase order and goods receiving contracts - Feature 12."""

from datetime import date
from decimal import Decimal

from pydantic import Field

from app.schemas._common import InputModel


class PurchaseOrderItemIn(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1_000_000)
    # Left empty -> the supplier's listed price, else the product's cost price.
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class PurchaseOrderCreate(InputModel):
    supplier_id: int = Field(gt=0)
    # Left empty -> the primary (central) warehouse.
    location_id: int | None = Field(default=None, gt=0)
    expected_date: date | None = None
    payment_terms: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)
    rfq_id: int | None = Field(default=None, gt=0)  # set by Feature 11 when converting a quotation
    items: list[PurchaseOrderItemIn] = Field(min_length=1)


class PurchaseOrderUpdate(InputModel):
    """Edit a DRAFT order. Only the fields sent are changed; `items` replaces every line."""

    supplier_id: int | None = Field(default=None, gt=0)
    location_id: int | None = Field(default=None, gt=0)
    expected_date: date | None = None
    payment_terms: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)
    items: list[PurchaseOrderItemIn] | None = Field(default=None, min_length=1)


class ReceiveItemIn(InputModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=1_000_000)


class GoodsReceiveRequest(InputModel):
    # Omitted -> everything still outstanding arrives in this delivery.
    items: list[ReceiveItemIn] | None = None
    delivery_note: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)
