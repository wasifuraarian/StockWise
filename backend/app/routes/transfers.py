"""FastAPI router for stock transfers between locations (/api/transfers)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.transfer_controller import TransferController
from app.core.permissions import INVENTORY_VIEWERS, TRANSFER_OPERATORS, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.transfer import TransferCreate, TransferReceive

router = APIRouter(prefix="/transfers", tags=["Stock Transfers"])


@router.get("")
def list_transfers(
    status_filter: str | None = Query(default=None, alias="status"),
    location_id: int | None = Query(default=None, gt=0),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*INVENTORY_VIEWERS, action="view stock transfers")),
):
    return TransferController(db).index(
        status=status_filter, location_id=location_id, search=search, limit=limit
    )


@router.get("/{transfer_id}")
def get_transfer(
    transfer_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*INVENTORY_VIEWERS, action="view stock transfers")),
):
    return TransferController(db).show(transfer_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: TransferCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*TRANSFER_OPERATORS, action="send stock transfers")),
):
    return TransferController(db).store(payload, user)


@router.post("/{transfer_id}/receive")
def receive_transfer(
    transfer_id: int,
    payload: TransferReceive,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*TRANSFER_OPERATORS, action="receive stock transfers")),
):
    return TransferController(db).receive(transfer_id, payload, user)


@router.post("/{transfer_id}/cancel")
def cancel_transfer(
    transfer_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*TRANSFER_OPERATORS, action="cancel stock transfers")),
):
    return TransferController(db).cancel(transfer_id, user)
