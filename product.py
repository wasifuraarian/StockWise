"""Product contracts - Md. Wasifur Rahman."""

from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas._common import InputModel, OutputModel


def _not_null(value):
    if value is None:
        raise ValueError("must not be empty")
    return value


class ProductCreate(InputModel):
    sku: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    category_id: int | None = None
    brand_id: int | None = None
    unit_id: int | None = None
    cost_price: float = Field(default=0, ge=0, le=99999999)
    selling_price: float = Field(default=0, ge=0, le=99999999)
    stock_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=10, ge=0)
    expiry_date: date | None = None


class ProductUpdate(InputModel):
    """Stock level is not editable here: it changes through counts and restocks."""

    sku: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    category_id: int | None = None
    brand_id: int | None = None
    unit_id: int | None = None
    cost_price: float | None = Field(default=None, ge=0, le=99999999)
    selling_price: float | None = Field(default=None, ge=0, le=99999999)
    reorder_level: int | None = Field(default=None, ge=0)
    expiry_date: date | None = None
    is_active: bool | None = None

    required_fields = field_validator(
        "sku", "name", "cost_price", "selling_price", "reorder_level", "is_active"
    )(_not_null)


class ProductOut(OutputModel):
    id: int
    sku: str
    name: str
    description: str | None = None
    category_id: int | None = None
    brand_id: int | None = None
    unit_id: int | None = None
    category_name: str | None = None
    brand_name: str | None = None
    unit_symbol: str | None = None
    cost_price: float
    selling_price: float
    stock_quantity: int
    reorder_level: int
    expiry_date: date | None = None
    is_active: bool
    is_low_stock: bool
    is_out_of_stock: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("cost_price", "selling_price", mode="before")
    @classmethod
    def _decimal_to_float(cls, value):
        return float(value) if value is not None else 0.0
