"""Shipment routes - Mehedi Hasan Somoy. MVC role: Router."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.shipment_controller import ShipmentController
from app.database.session import get_db
from app.schemas.shipment import ShipmentCreate, ShipmentOut, ShipmentPlan

router = APIRouter(
    prefix="/shipments", tags=["Mehedi Hasan Somoy | Shipments & Delivery Planning"]
)


@router.get("", response_model=list[ShipmentOut])
def list_shipments(db: Session = Depends(get_db)):
    return ShipmentController(db).index()


@router.post("", response_model=ShipmentOut, status_code=status.HTTP_201_CREATED)
def create_shipment(payload: ShipmentCreate, db: Session = Depends(get_db)):
    return ShipmentController(db).store(payload)


@router.patch("/{shipment_id}/plan", response_model=ShipmentOut)
def plan_shipment(shipment_id: int, payload: ShipmentPlan, db: Session = Depends(get_db)):
    return ShipmentController(db).plan(shipment_id, payload)


@router.patch("/{shipment_id}/advance", response_model=ShipmentOut)
def advance_shipment(shipment_id: int, db: Session = Depends(get_db)):
    return ShipmentController(db).advance(shipment_id)


@router.delete("/{shipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shipment(shipment_id: int, db: Session = Depends(get_db)):
    ShipmentController(db).destroy(shipment_id)
