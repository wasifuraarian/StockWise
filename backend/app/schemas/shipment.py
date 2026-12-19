"""Shipment contracts - Mehedi Hasan Somoy."""

from datetime import date, datetime

from pydantic import Field, model_validator

from app.schemas._common import InputModel, OutputModel


class ShipmentCreate(InputModel):
    origin_location_id: int | None = None  # a warehouse
    origin_supplier: str | None = Field(default=None, max_length=100)  # or a supplier name
    destination_location_id: int
    weight_kg: int = Field(gt=0)

    @model_validator(mode="after")
    def _one_origin(self):
        self.origin_supplier = self.origin_supplier or None
        if (self.origin_location_id is None) == (self.origin_supplier is None):
            raise ValueError("choose either a warehouse or a supplier as the origin")
        return self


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
    origin_location_id: int | None
    destination_location_id: int
    weight_kg: int
    status: str
    vehicle_id: int | None
    plate_number: str | None
    driver_id: int | None
    driver_name: str | None
    delivery_date: date | None
    events: list[EventOut]


class VehicleBrief(OutputModel):
    plate_number: str
    model: str
    capacity_kg: int
    status: str


class DriverProfileOut(OutputModel):
    full_name: str
    email: str | None
    phone: str
    license_number: str
    license_expiry: date | None
    status: str
    vehicle: VehicleBrief | None
    today_total: int
    today_delivered: int
    today_on_road: int
    upcoming: list[ShipmentOut]


class NotificationOut(OutputModel):
    id: int
    shipment_id: int
    shipment_number: str
    location_id: int
    location_name: str
    message: str
    is_read: bool
    created_at: datetime


class LocationBrief(OutputModel):
    id: int
    name: str
    kind: str
