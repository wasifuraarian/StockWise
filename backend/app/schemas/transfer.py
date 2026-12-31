"""Pydantic v2 request schemas for Cross-location stock transfers."""

from pydantic import BaseModel, Field, field_validator


class TransferItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100000)
    note: str | None = Field(default=None, max_length=255)


class TransferCreate(BaseModel):
    source_location_id: int = Field(gt=0)
    destination_location_id: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=1000)
    items: list[TransferItemCreate] = Field(min_length=1, max_length=200)

    @field_validator("notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None


class TransferReceiveItem(BaseModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=100000)


class TransferReceive(BaseModel):
    """Confirm delivery. Leave items out to receive everything still on the road."""

    items: list[TransferReceiveItem] | None = None
    close_short: bool = Field(
        default=False,
        description="Return the units that did not arrive to the sending location and close the transfer.",
    )
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("items")
    @classmethod
    def _no_repeats(cls, value):
        if value and len({entry.item_id for entry in value}) != len(value):
            raise ValueError("each transfer item can appear only once")
        return value
