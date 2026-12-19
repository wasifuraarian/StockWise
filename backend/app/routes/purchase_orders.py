"""FastAPI router for Purchase Orders & Goods Receiving (/api/purchase-orders) - Feature 12."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.controllers.purchase_order_controller import PurchaseOrderController
from app.core.permissions import OWNER, WAREHOUSE_MANAGER, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.purchase_order import (
    GoodsReceiveRequest,
    PurchaseOrderCreate,
    PurchaseOrderUpdate,
)

# Buying stock is a warehouse-side job; shops and cashiers have no access.
PURCHASE_ORDER_STAFF = (OWNER, WAREHOUSE_MANAGER)

router = APIRouter(prefix="/purchase-orders", tags=["Purchase Orders & Goods Receiving"])


def _staff(action: str):
    return Depends(require_roles(*PURCHASE_ORDER_STAFF, action=action))


@router.get("/options")
def order_form_options(db: Session = Depends(get_db), _: User = _staff("view purchase orders")):
    return PurchaseOrderController(db).options()


@router.get("")
def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    supplier_id: int | None = Query(default=None, gt=0),
    search: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = _staff("view purchase orders"),
):
    return PurchaseOrderController(db).index(
        status_filter=status_filter, supplier_id=supplier_id, search=search, limit=limit
    )


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), _: User = _staff("view purchase orders")):
    return PurchaseOrderController(db).show(order_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_order(
    payload: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    user: User = _staff("create purchase orders"),
):
    return PurchaseOrderController(db).store(payload, user)


@router.patch("/{order_id}")
def update_order(
    order_id: int,
    payload: PurchaseOrderUpdate,
    db: Session = Depends(get_db),
    _: User = _staff("edit purchase orders"),
):
    return PurchaseOrderController(db).update(order_id, payload)


@router.post("/{order_id}/send")
def send_order(order_id: int, db: Session = Depends(get_db), user: User = _staff("send purchase orders")):
    return PurchaseOrderController(db).send(order_id, user)


@router.post("/{order_id}/cancel")
def cancel_order(order_id: int, db: Session = Depends(get_db), _: User = _staff("cancel purchase orders")):
    return PurchaseOrderController(db).cancel(order_id)


@router.post("/{order_id}/receive")
def receive_goods(
    order_id: int,
    payload: GoodsReceiveRequest,
    db: Session = Depends(get_db),
    user: User = _staff("receive goods"),
):
    return PurchaseOrderController(db).receive(order_id, payload, user)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: int, db: Session = Depends(get_db), _: User = _staff("delete purchase orders")):
    PurchaseOrderController(db).destroy(order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
