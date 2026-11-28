"""Shared Pydantic configuration."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InputModel(BaseModel):
    """Request body: strips whitespace from strings."""

    model_config = ConfigDict(str_strip_whitespace=True)


class OutputModel(BaseModel):
    """Response body: built straight from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class TimestampedOut(OutputModel):
    created_at: datetime | None = None
