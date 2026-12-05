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

