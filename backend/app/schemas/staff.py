"""Pydantic v2 schemas for Shop & Staff Management."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

StaffRole = Literal["OWNER", "WAREHOUSE_MANAGER", "SHOP_MANAGER", "CASHIER"]
LocationKind = Literal["SHOP", "WAREHOUSE"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _check_password(value: str) -> str:
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("use at least one letter and one number")
    return value


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: StaffRole
    location_id: int | None = Field(default=None, gt=0)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = _clean(value) or ""
        if len(value) < 2:
            raise ValueError("enter the person's full name")
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_RE.match(value):
            raise ValueError("enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return _check_password(value)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return _clean(value)


class StaffUpdate(BaseModel):
    """Only the fields that are sent are changed (PATCH)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: StaffRole | None = None
    location_id: int | None = Field(default=None, gt=0)
    clear_location: bool = False
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return _clean(value)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return _clean(value) or ""


class PasswordReset(BaseModel):
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return _check_password(value)


class ShopCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    kind: LocationKind = "SHOP"
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = _clean(value) or ""
        if len(value) < 2:
            raise ValueError("enter a branch name")
        return value

    @field_validator("address", "phone")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean(value)


class ShopUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return _clean(value)

    @field_validator("address", "phone")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean(value) or ""
