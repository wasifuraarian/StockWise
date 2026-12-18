"""Pydantic v2 request schemas for POS Billing."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PaymentMethod = Literal["CASH", "CARD", "MOBILE"]
DiscountType = Literal["NONE", "AMOUNT", "PERCENT"]


class SaleItemInput(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=10000)
    line_discount: Decimal = Field(default=Decimal("0.00"), ge=0, le=1000000)


class SalePaymentInput(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(gt=0, le=10000000)
    reference: str | None = Field(default=None, max_length=80)

    @field_validator("reference")
    @classmethod
    def _strip_ref(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SaleCreate(BaseModel):
    location_id: int = Field(gt=0)
    items: list[SaleItemInput] = Field(min_length=1)
    payments: list[SalePaymentInput] = Field(min_length=1)
    discount_type: DiscountType = "NONE"
    discount_value: Decimal = Field(default=Decimal("0.00"), ge=0, le=1000000)
    vat_rate: Decimal | None = Field(default=None, ge=0, le=100)
    customer_name: str | None = Field(default=None, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=30)
    customer_email: str | None = Field(default=None, max_length=255)
    send_email_receipt: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("customer_name", "customer_phone", "customer_email", "notes")
    @classmethod
    def _strip_str(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SaleVoidRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Give a short reason (at least 3 characters).")
        return cleaned


class SaleEmailRequest(BaseModel):
    email: str | None = Field(default=None, max_length=255)

    @field_validator("email")
    @classmethod
    def _strip_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
