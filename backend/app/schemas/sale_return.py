"""Pydantic v2 request schemas for Sales History & Customer Returns."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

RefundMethod = Literal["CASH", "CARD", "MOBILE"]


class ReturnItemInput(BaseModel):
    sale_item_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=10000)


class ReturnCreate(BaseModel):
    sale_id: int = Field(gt=0)
    items: list[ReturnItemInput] = Field(min_length=1)
    refund_method: RefundMethod = "CASH"
    reason: str = Field(min_length=3, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Give a short reason (at least 3 characters).")
        return cleaned

    @field_validator("notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def _no_duplicate_lines(self):
        ids = [item.sale_item_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("The same sale line appears twice. Merge the quantities.")
        return self
