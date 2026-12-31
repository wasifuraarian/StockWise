"""Vehicle & Driver routes.

MVC role: Router. Owned by Mehedi Hasan Somoy - "Vehicle & Driver Management".
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.driver_controller import DriverController
from app.controllers.vehicle_controller import VehicleController
from app.core.permissions import OWNER, WAREHOUSE_MANAGER, require_roles
from app.database.session import get_db
from app.routes import invoices, shipments, supplier_returns
from app.schemas.fleet import (
    AssignDriver,
    DriverCreate,
    DriverOut,
    DriverUpdate,
    VehicleCreate,
    VehicleOut,
    VehicleUpdate,
)

router = APIRouter(
    prefix="/fleet", tags=["Mehedi Hasan Somoy | Vehicle & Driver Management"]
)

# Driver profiles (and their sign-in accounts) are managed by owners and warehouse managers.
can_manage = require_roles(OWNER, WAREHOUSE_MANAGER, action="manage drivers")


# --------------------------------------------------------------------------- #
# Vehicles
# --------------------------------------------------------------------------- #
@router.get("/vehicles", response_model=list[VehicleOut])
def list_vehicles(status_filter: str | None = None, db: Session = Depends(get_db)):
    return VehicleController(db).index(status_filter=status_filter)


@router.post(
    "/vehicles", response_model=VehicleOut, status_code=status.HTTP_201_CREATED
)
def create_vehicle(payload: VehicleCreate, db: Session = Depends(get_db)):
    return VehicleController(db).store(payload)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(
    vehicle_id: int, payload: VehicleUpdate, db: Session = Depends(get_db)
):
    return VehicleController(db).update(vehicle_id, payload)


@router.patch("/vehicles/{vehicle_id}/driver", response_model=VehicleOut)
def assign_driver(
    vehicle_id: int, payload: AssignDriver, db: Session = Depends(get_db)
):
    return VehicleController(db).assign_driver(vehicle_id, payload)


@router.delete("/vehicles/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    VehicleController(db).destroy(vehicle_id)


# --------------------------------------------------------------------------- #
# Drivers
# --------------------------------------------------------------------------- #
@router.get("/driver-accounts")
def list_driver_accounts(
    db: Session = Depends(get_db),
    _=Depends(require_roles(OWNER, WAREHOUSE_MANAGER, action="see driver accounts")),
):
    return DriverController(db).accounts()


@router.get("/drivers", response_model=list[DriverOut])
def list_drivers(
    search: str | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
):
    return DriverController(db).index(search=search, status_filter=status_filter)


@router.post(
    "/drivers",
    response_model=DriverOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(can_manage)],
)
def create_driver(payload: DriverCreate, db: Session = Depends(get_db)):
    return DriverController(db).store(payload)


@router.patch(
    "/drivers/{driver_id}", response_model=DriverOut, dependencies=[Depends(can_manage)]
)
def update_driver(
    driver_id: int, payload: DriverUpdate, db: Session = Depends(get_db)
):
    return DriverController(db).update(driver_id, payload)


@router.delete(
    "/drivers/{driver_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(can_manage)],
)
def delete_driver(driver_id: int, db: Session = Depends(get_db)):
    DriverController(db).destroy(driver_id)


# Shipment Tracking & Delivery Planning (served under /api/fleet/shipments).
router.include_router(shipments.router)
# Supplier Invoices & Payments (Feature 18) and Returns to Supplier (Feature 20).
router.include_router(invoices.router)
router.include_router(invoices.balances_router)
router.include_router(supplier_returns.router)
