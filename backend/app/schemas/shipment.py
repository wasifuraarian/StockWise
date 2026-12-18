"""Shipment contracts - Mehedi Hasan Somoy."""

from datetime import date, datetime

from pydantic import Field

from app.schemas._common import InputModel, OutputModel


class ShipmentCreate(InputModel):
    origin: str = Field(min_length=1, max_length=100)
    destination: str = Field(min_length=1, max_length=100)
    weight_kg: int = Field(gt=0)


class ShipmentPlan(InputModel):
    vehicle_id: int
    delivery_date: date


class EventOut(OutputModel):
    status: str
    created_at: datetime


class ShipmentOut(OutputModel):
    id: int
    shipment_number: str
    origin: str
    destination: str
    weight_kg: int
    status: str
    vehicle_id: int | None
    plate_number: str | None
    driver_name: str | None
    delivery_date: date | None
    events: list[EventOut]
