"""Vehicle & Driver contracts - Mehedi Hasan Somoy."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas._common import InputModel, OutputModel

VehicleStatus = Literal["AVAILABLE", "IN_TRANSIT", "MAINTENANCE"]
DriverStatus = Literal["ACTIVE", "ON_LEAVE", "INACTIVE"]


def _not_null(value):
    if value is None:
        raise ValueError("must not be empty")
    return value


class VehicleCreate(InputModel):
    plate_number: str = Field(min_length=1, max_length=20)
    model: str = Field(min_length=1, max_length=80)
    capacity_kg: int = Field(default=0, ge=0)
    status: VehicleStatus = "AVAILABLE"
    driver_id: int | None = None


class VehicleUpdate(InputModel):
    plate_number: str | None = Field(default=None, min_length=1, max_length=20)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    capacity_kg: int | None = Field(default=None, ge=0)
    status: VehicleStatus | None = None
    required_fields = field_validator("plate_number", "model", "capacity_kg", "status")(
        _not_null
    )


class AssignDriver(InputModel):
    driver_id: int | None = None


class VehicleOut(OutputModel):
    id: int
    plate_number: str
    model: str
    capacity_kg: int
    status: str
    driver_id: int | None = None
    driver_name: str | None = None
    created_at: datetime | None = None


class DriverCreate(InputModel):
    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=1, max_length=20)
    license_number: str = Field(min_length=1, max_length=40)
    license_expiry: date | None = None
    status: DriverStatus = "ACTIVE"
    user_id: int | None = None


class DriverUpdate(InputModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, min_length=1, max_length=20)
    license_number: str | None = Field(default=None, min_length=1, max_length=40)
    license_expiry: date | None = None
    status: DriverStatus | None = None
    user_id: int | None = None
    required_fields = field_validator("full_name", "phone", "license_number", "status")(
        _not_null
    )


class DriverOut(OutputModel):
    id: int
    full_name: str
    phone: str
    license_number: str
    license_expiry: date | None = None
    status: str
    user_id: int | None = None
    created_at: datetime | None = None


class DriverAccountOut(OutputModel):
    id: int
    full_name: str
    email: str
