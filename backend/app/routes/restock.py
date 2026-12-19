"""FastAPI router for Shop Restock Orders (/api/restock-orders)."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.controllers.restock_controller import RestockOrderController
from app.core.permissions import (
    RESTOCK_APPROVERS,
    RESTOCK_DISPATCHERS,
    RESTOCK_RECEIVERS,
    RESTOCK_REQUESTERS,
    RESTOCK_VIEWERS,
    require_roles,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.restock import (
    RestockApproveRequest,
    RestockDispatchRequest,
    RestockItemCreate,
    RestockOrderCreate,
    RestockReceiveRequest,
    RestockStatusUpdate,
)

router = APIRouter(prefix="/restock-orders", tags=["Restock Orders"])


@router.get("/locations")
def list_locations(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_VIEWERS, action="view restock locations")),
):
    return RestockOrderController(db).locations()


@router.get("")
def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    location_id: int | None = Query(default=None, gt=0),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_VIEWERS, action="view restock orders")),
):
    return RestockOrderController(db).index(
        status_filter=status_filter,
        location_id=location_id,
        search=search,
        limit=limit,
    )


@router.get("/{order_id}")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_VIEWERS, action="view restock orders")),
):
    return RestockOrderController(db).show(order_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_order(
    payload: RestockOrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RESTOCK_REQUESTERS, action="create restock orders")),
):
    return RestockOrderController(db).store(payload, user)


@router.patch("/{order_id}/status")
def update_status(
    order_id: int,
    payload: RestockStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RESTOCK_RECEIVERS, action="update restock order status")),
):
    # The controller checks the role for the specific target status (approve / order /
    # dispatch / cancel need more than "receive"), so a shop manager cannot approve
    # or dispatch their own order through this endpoint.
    return RestockOrderController(db).update_status(order_id, payload, user)


@router.post("/{order_id}/approve")
def approve_order(
    order_id: int,
    payload: RestockApproveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RESTOCK_APPROVERS, action="approve restock orders")),
):
    return RestockOrderController(db).approve(order_id, payload, user)


@router.post("/{order_id}/dispatch")
def dispatch_order(
    order_id: int,
    payload: RestockDispatchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RESTOCK_DISPATCHERS, action="dispatch restock orders")),
):
    return RestockOrderController(db).dispatch(order_id, payload, user)


@router.post("/{order_id}/receive")
def receive_order(
    order_id: int,
    payload: RestockReceiveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RESTOCK_RECEIVERS, action="receive restock orders")),
):
    return RestockOrderController(db).receive(order_id, payload, user)


@router.post("/{order_id}/items", status_code=status.HTTP_201_CREATED)
def add_item(
    order_id: int,
    payload: RestockItemCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_REQUESTERS, action="edit restock orders")),
):
    return RestockOrderController(db).add_item(order_id, payload)


@router.delete("/{order_id}/items/{item_id}")
def remove_item(
    order_id: int,
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_REQUESTERS, action="edit restock orders")),
):
    return RestockOrderController(db).remove_item(order_id, item_id)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*RESTOCK_APPROVERS, action="delete restock orders")),
):
    RestockOrderController(db).destroy(order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
