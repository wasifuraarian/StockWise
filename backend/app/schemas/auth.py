"""Sign-in and registration contracts."""

import re
from typing import Literal

from pydantic import ConfigDict, Field, field_validator

from app.schemas._common import InputModel, OutputModel

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class _AuthInput(InputModel):
    # Passwords must be kept exactly as typed, so whitespace is stripped per field.
    model_config = ConfigDict(str_strip_whitespace=False)

    @field_validator("email", check_fields=False)
    @classmethod
    def _clean_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.match(value):
            raise ValueError("enter a valid email address")
        return value


class RegisterRequest(_AuthInput):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("enter your full name")
        return value

    @field_validator("password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("use at least one letter and one number")
        return value


class LoginRequest(_AuthInput):
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)
    # The "Sign in as" choice on the login screen. The server checks it against
    # the account's real role; it never grants a role. Omitted = no check.
    login_as: Literal[
        "OWNER", "WAREHOUSE_MANAGER", "SHOP_MANAGER", "CASHIER", "SUPPLIER", "DRIVER"
    ] | None = None


class UserOut(OutputModel):
    id: int
    full_name: str
    email: str
    role: str = "CASHIER"
    location_id: int | None = None
    location_name: str | None = None


class AuthOut(OutputModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
