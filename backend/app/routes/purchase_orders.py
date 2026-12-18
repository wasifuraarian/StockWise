"""Purchase order routes.

MVC role: Router. Owned by Tadline Kabir - Feature 12
"Purchase Orders & Goods Receiving". Warehouse staff only.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.purchase_order_controller import PurchaseOrderController
from app.core.permissions import OWNER, WAREHOUSE_MANAGER, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderItemCreate,
    PurchaseOrderItemUpdate,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
    ReceiveGoods,
)

procurement_staff = require_roles(
    OWNER, WAREHOUSE_MANAGER, action="manage purchase orders"
)

router = APIRouter(
    prefix="/purchase-orders",
    tags=["Tadline | Purchase Orders & Goods Receiving"],
    dependencies=[Depends(procurement_staff)],
)


@router.get("", response_model=list[PurchaseOrderOut])
def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    supplier_id: int | None = Query(default=None, gt=0),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    return PurchaseOrderController(db).index(
        status_filter=status_filter,
        supplier_id=supplier_id,
        search=search,
        limit=limit,
    )


@router.get("/{order_id}", response_model=PurchaseOrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    return PurchaseOrderController(db).show(order_id)


@router.post("", response_model=PurchaseOrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(procurement_staff),
):
    return PurchaseOrderController(db).store(payload, user)


@router.patch("/{order_id}", response_model=PurchaseOrderOut)
def update_order(
    order_id: int, payload: PurchaseOrderUpdate, db: Session = Depends(get_db)
):
    return PurchaseOrderController(db).update(order_id, payload)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    PurchaseOrderController(db).destroy(order_id)


@router.post(
    "/{order_id}/items",
    response_model=PurchaseOrderOut,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    order_id: int, payload: PurchaseOrderItemCreate, db: Session = Depends(get_db)
):
    return PurchaseOrderController(db).add_item(order_id, payload)


@router.patch("/{order_id}/items/{item_id}", response_model=PurchaseOrderOut)
def update_item(
    order_id: int,
    item_id: int,
    payload: PurchaseOrderItemUpdate,
    db: Session = Depends(get_db),
):
    return PurchaseOrderController(db).update_item(order_id, item_id, payload)


@router.delete("/{order_id}/items/{item_id}", response_model=PurchaseOrderOut)
def remove_item(order_id: int, item_id: int, db: Session = Depends(get_db)):
    return PurchaseOrderController(db).remove_item(order_id, item_id)


@router.post("/{order_id}/send", response_model=PurchaseOrderOut)
def send_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(procurement_staff),
):
    return PurchaseOrderController(db).send(order_id, user)


@router.post("/{order_id}/cancel", response_model=PurchaseOrderOut)
def cancel_order(order_id: int, db: Session = Depends(get_db)):
    return PurchaseOrderController(db).cancel(order_id)


@router.post("/{order_id}/receive", response_model=PurchaseOrderOut)
def receive_goods(
    order_id: int,
    payload: ReceiveGoods,
    db: Session = Depends(get_db),
    user: User = Depends(procurement_staff),
):
    return PurchaseOrderController(db).receive(order_id, payload, user)
