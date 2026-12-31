"""Shipment routes - Mehedi Hasan Somoy. MVC role: Router."""

from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.shipment_controller import ShipmentController
from app.core.permissions import (
    DRIVER,
    OWNER,
    SHOP_MANAGER,
    WAREHOUSE_MANAGER,
    require_roles,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.shipment import (
    DriverProfileOut,
    LocationBrief,
    NotificationOut,
    PoShipmentOption,
    ShipmentCreate,
    ShipmentOut,
    ShipmentPlan,
)

router = APIRouter(
    prefix="/shipments", tags=["Mehedi Hasan Somoy | Shipments & Delivery Planning"]
)

# Managers plan and create shipments; a driver may also move their own shipments along.
can_manage = require_roles(OWNER, WAREHOUSE_MANAGER, action="manage shipments")
can_update = require_roles(OWNER, WAREHOUSE_MANAGER, DRIVER, action="update a shipment")
is_driver = require_roles(DRIVER, action="open the driver schedule")
can_see_alerts = require_roles(
    OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, action="see shipment notifications"
)


@router.get("", response_model=list[ShipmentOut], dependencies=[Depends(can_manage)])
def list_shipments(db: Session = Depends(get_db)):
    return ShipmentController(db).index()


@router.get(
    "/purchase-orders", response_model=list[PoShipmentOption], dependencies=[Depends(can_manage)]
)
def list_open_purchase_orders(db: Session = Depends(get_db)):
    return ShipmentController(db).purchase_orders()


@router.get("/locations", response_model=list[LocationBrief], dependencies=[Depends(can_manage)])
def list_locations(db: Session = Depends(get_db)):
    return ShipmentController(db).locations()


@router.get("/schedule", response_model=list[ShipmentOut], dependencies=[Depends(can_manage)])
def driver_schedule(driver_id: int, day: date | None = None, db: Session = Depends(get_db)):
    return ShipmentController(db).schedule(driver_id, day)


@router.get("/my-profile", response_model=DriverProfileOut)
def my_profile(user: User = Depends(is_driver), db: Session = Depends(get_db)):
    return ShipmentController(db).my_profile(user)


@router.get("/my-schedule", response_model=list[ShipmentOut])
def my_schedule(
    day: date | None = None, user: User = Depends(is_driver), db: Session = Depends(get_db)
):
    return ShipmentController(db).my_schedule(user, day)


@router.get(
    "/notifications", response_model=list[NotificationOut], dependencies=[Depends(can_see_alerts)]
)
def list_notifications(db: Session = Depends(get_db)):
    return ShipmentController(db).notifications()


@router.patch("/notifications/read-all", dependencies=[Depends(can_see_alerts)])
def read_all_notifications(location_id: int | None = None, db: Session = Depends(get_db)):
    return ShipmentController(db).mark_all_read(location_id)


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationOut,
    dependencies=[Depends(can_see_alerts)],
)
def read_notification(notification_id: int, db: Session = Depends(get_db)):
    return ShipmentController(db).mark_read(notification_id)


@router.post(
    "",
    response_model=ShipmentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(can_manage)],
)
def create_shipment(payload: ShipmentCreate, db: Session = Depends(get_db)):
    return ShipmentController(db).store(payload)


@router.patch(
    "/{shipment_id}/plan", response_model=ShipmentOut, dependencies=[Depends(can_manage)]
)
def plan_shipment(shipment_id: int, payload: ShipmentPlan, db: Session = Depends(get_db)):
    return ShipmentController(db).plan(shipment_id, payload)


@router.patch("/{shipment_id}/advance", response_model=ShipmentOut)
def advance_shipment(
    shipment_id: int, user: User = Depends(can_update), db: Session = Depends(get_db)
):
    return ShipmentController(db).advance(shipment_id, user)


@router.delete(
    "/{shipment_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(can_manage)]
)
def delete_shipment(shipment_id: int, db: Session = Depends(get_db)):
    ShipmentController(db).destroy(shipment_id)
