"""Supplier invoice and payment contracts - Feature 18, Mehedi Hasan Somoy."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas._common import InputModel, OutputModel

Money = Decimal


class InvoiceItemIn(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1_000_000)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class InvoiceCreate(InputModel):
    purchase_order_id: int = Field(gt=0)
    supplier_invoice_number: str = Field(min_length=1, max_length=60)
    invoice_date: date
    notes: str | None = Field(default=None, max_length=2000)
    items: list[InvoiceItemIn] = Field(min_length=1, max_length=100)


class InvoiceReview(InputModel):
    decision: Literal["APPROVE", "REJECT"]
    note: str = Field(min_length=3, max_length=255)


class BankPaymentIn(InputModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    bank_name: str = Field(min_length=2, max_length=80)
    reference: str = Field(min_length=4, max_length=80)


class BkashStartIn(InputModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    wallet_number: str = Field(min_length=1, max_length=20)


class BkashExecuteIn(InputModel):
    pin: str | None = Field(default=None, max_length=20)


class InvoiceItemOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    quantity: int
    unit_price: Money
    line_total: Money
    po_quantity: int
    received_quantity: int
    po_unit_price: Money | None
    issue: str | None


class PaymentOut(OutputModel):
    id: int
    payment_number: str
    invoice_id: int
    amount: Money
    method: str
    status: str
    reference: str | None
    bank_name: str | None
    wallet_number: str | None
    failure_reason: str | None
    paid_by: str | None
    paid_at: datetime | None
    created_at: datetime | None


class InvoiceOut(OutputModel):
    id: int
    invoice_number: str
    supplier_invoice_number: str
    supplier_id: int
    supplier_name: str
    supplier_phone: str | None
    purchase_order_id: int
    po_number: str
    invoice_date: date
    due_date: date
    total_amount: Money
    status: str
    flagged_lines: int
    discrepancy_summary: str | None
    notes: str | None
    created_by: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    review_note: str | None
    created_at: datetime | None
    items: list[InvoiceItemOut]
    payments: list[PaymentOut]
    # Worked out from the payments and the supplier's return credit (APPROVED invoices only).
    payment_status: str | None = None
    paid_amount: Money = Decimal("0.00")
    credit_applied: Money = Decimal("0.00")
    balance: Money = Decimal("0.00")
    is_overdue: bool = False


class BkashStartOut(OutputModel):
    payment: PaymentOut
    mode: str  # "simulated" or "sandbox"
    checkout_url: str | None = None


class PoLineOption(OutputModel):
    product_id: int
    product_name: str
    sku: str
    ordered: int
    received: int
    already_invoiced: int
    unit_price: Money


class PoOption(OutputModel):
    id: int
    po_number: str
    status: str
    supplier_id: int
    supplier_name: str
    payment_terms: str | None
    items: list[PoLineOption]


class SupplierBalanceOut(OutputModel):
    supplier_id: int
    supplier_name: str
    payment_terms: str | None
    invoiced: Money
    paid: Money
    credits: Money
    outstanding: Money
    unapplied_credit: Money
    pending_review: Money
    overdue: Money
    open_invoices: int
