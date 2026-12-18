"""Category / Brand / Unit contracts - Tadline Kabir."""

from pydantic import Field, field_validator

from app.schemas._common import InputModel, OutputModel


def _not_null(value):
    if value is None:
        raise ValueError("must not be empty")
    return value


class CategoryCreate(InputModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = None


class CategoryUpdate(InputModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = None
    name_required = field_validator("name")(_not_null)


class CategoryOut(OutputModel):
    id: int
    name: str
    description: str | None = None


class BrandCreate(CategoryCreate):
    pass


class BrandUpdate(CategoryUpdate):
    pass


class BrandOut(CategoryOut):
    pass


class UnitCreate(InputModel):
    name: str = Field(min_length=1, max_length=50)
    symbol: str = Field(min_length=1, max_length=10)


class UnitUpdate(InputModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    symbol: str | None = Field(default=None, min_length=1, max_length=10)
    required_fields = field_validator("name", "symbol")(_not_null)


class UnitOut(OutputModel):
    id: int
    name: str
    symbol: str

PAYMENT_TERMS = ("Cash on Delivery", "Net 7", "Net 15", "Net 30", "Net 60")
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
PHONE_PATTERN = r"^[0-9+\-\s()]{7,20}$"


def _check_terms(value):
    if value is not None and value not in PAYMENT_TERMS:
        raise ValueError(f"must be one of: {', '.join(PAYMENT_TERMS)}")
    return value


class SupplierCreate(InputModel):
    name: str = Field(min_length=1, max_length=120)
    contact_person: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=120, pattern=EMAIL_PATTERN)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    address: str | None = None
    payment_terms: str = "Net 30"
    is_active: bool = True
    terms_valid = field_validator("payment_terms")(_check_terms)


class SupplierUpdate(InputModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    contact_person: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=120, pattern=EMAIL_PATTERN)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    address: str | None = None
    payment_terms: str | None = None
    is_active: bool | None = None
    required_fields = field_validator("name", "payment_terms", "is_active")(_not_null)
    terms_valid = field_validator("payment_terms")(_check_terms)


class SupplierOut(OutputModel):
    id: int
    code: str | None = None
    name: str
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_terms: str
    is_active: bool
    total_deliveries: int = 0
    on_time_deliveries: int = 0
    rating: float = 0.0
    product_count: int = 0


class SupplierProductIn(InputModel):
    product_id: int = Field(gt=0)
    supplier_price: float | None = Field(default=None, ge=0)
    lead_time_days: int | None = Field(default=None, ge=0, le=365)


class SupplierProductOut(OutputModel):
    id: int
    product_id: int
    product_name: str
    product_code: str | None = None
    supplier_price: float | None = None
    lead_time_days: int | None = None


class SupplierDetailOut(SupplierOut):
    products: list[SupplierProductOut] = []


class SupplierDeliveryIn(InputModel):
    on_time: bool
