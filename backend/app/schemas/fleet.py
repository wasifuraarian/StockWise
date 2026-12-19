"""Vehicle & Driver contracts - Mehedi Hasan Somoy."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator, model_validator

from app.schemas._common import InputModel, OutputModel

VehicleStatus = Literal["AVAILABLE", "IN_TRANSIT", "MAINTENANCE"]
DriverStatus = Literal["ACTIVE", "ON_LEAVE", "INACTIVE"]


def _not_null(value):
    if value is None:
        raise ValueError("must not be empty")
    return value


class _DriverLogin(InputModel):
    """Optional: create the driver's own sign-in account together with the profile."""

    login_email: str | None = Field(default=None, max_length=255)
    # Kept exactly as typed (no trimming), like the sign-in form.
    login_password: (
        Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)]
        | None
    ) = None

    @field_validator("login_email")
    @classmethod
    def _clean_email(cls, value):
        if value is None or not value.strip():
            return None
        value = value.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value):
            raise ValueError("enter a valid email address")
        return value

    @field_validator("login_password")
    @classmethod
    def _strong_enough(cls, value):
        if value is not None and (not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value)):
            raise ValueError("use at least one letter and one number")
        return value

    @model_validator(mode="after")
    def _both_or_neither(self):
        if (self.login_email is None) != (self.login_password is None):
            raise ValueError("enter both an email and a password for the driver's login")
        return self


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
    move: bool = False  # True = take the driver off their current vehicle first


class VehicleOut(OutputModel):
    id: int
    plate_number: str
    model: str
    capacity_kg: int
    status: str
    driver_id: int | None = None
    driver_name: str | None = None
    created_at: datetime | None = None


class DriverCreate(_DriverLogin):
    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=1, max_length=20)
    license_number: str = Field(min_length=1, max_length=40)
    license_expiry: date | None = None
    status: DriverStatus = "ACTIVE"
    user_id: int | None = None


class DriverUpdate(_DriverLogin):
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
