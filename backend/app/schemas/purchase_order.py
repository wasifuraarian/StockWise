"""Purchase order contracts - Tadline Kabir (Feature 12)."""

from datetime import date, datetime

from pydantic import Field

from app.schemas._common import InputModel, OutputModel


class PurchaseOrderItemCreate(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    # Blank = the supplier's price for the product, else the product's cost price.
    unit_price: float | None = Field(default=None, ge=0)


class PurchaseOrderItemUpdate(InputModel):
    quantity: int | None = Field(default=None, gt=0)
    unit_price: float | None = Field(default=None, ge=0)


class PurchaseOrderCreate(InputModel):
    supplier_id: int = Field(gt=0)
    location_id: int | None = Field(default=None, gt=0)
    expected_date: date | None = None
    notes: str | None = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)


class PurchaseOrderUpdate(InputModel):
    location_id: int | None = Field(default=None, gt=0)
    expected_date: date | None = None
    notes: str | None = None


class ReceiveLine(InputModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class ReceiveGoods(InputModel):
    lines: list[ReceiveLine] = Field(min_length=1)
    note: str | None = Field(default=None, max_length=255)


class PurchaseOrderItemOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    unit_symbol: str | None = None
    quantity: int
    unit_price: float
    received_quantity: int
    remaining_quantity: int
    line_total: float


class ReceiptItemOut(OutputModel):
    id: int
    item_id: int
    product_name: str
    quantity: int


class ReceiptOut(OutputModel):
    id: int
    receipt_number: str
    received_by: str
    note: str | None = None
    created_at: datetime | None = None
    items: list[ReceiptItemOut] = []


class PurchaseOrderOut(OutputModel):
    id: int
    po_number: str
    supplier_id: int
    supplier_name: str
    location_id: int | None = None
    location_name: str | None = None
    status: str
    order_date: date
    expected_date: date | None = None
    notes: str | None = None
    created_by: str
    sent_by: str | None = None
    sent_at: datetime | None = None
    completed_at: datetime | None = None
    items: list[PurchaseOrderItemOut]
    receipts: list[ReceiptOut] = []
    total_quantity: int
    received_total: int
    total_amount: float
    is_overdue: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None
