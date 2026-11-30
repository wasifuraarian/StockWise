"""Shop restock order routes.

MVC role: Router. Owned by Md Moniruzzaman - "Shop Restock Orders".
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.restock_controller import RestockOrderController
from app.database.session import get_db
from app.schemas.restock import (
    RestockItemCreate,
    RestockOrderCreate,
    RestockOrderOut,
    RestockStatusUpdate,
)

router = APIRouter(
    prefix="/restock-orders", tags=["Moniruzzaman | Shop Restock Orders"]
)


@router.get("", response_model=list[RestockOrderOut])
def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    return RestockOrderController(db).index(
        status_filter=status_filter, search=search, limit=limit
    )


@router.get("/{order_id}", response_model=RestockOrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    return RestockOrderController(db).show(order_id)


@router.post("", response_model=RestockOrderOut, status_code=status.HTTP_201_CREATED)
def create_order(payload: RestockOrderCreate, db: Session = Depends(get_db)):
    return RestockOrderController(db).store(payload)


@router.patch("/{order_id}/status", response_model=RestockOrderOut)
def update_status(
    order_id: int, payload: RestockStatusUpdate, db: Session = Depends(get_db)
):
    return RestockOrderController(db).update_status(order_id, payload)


@router.post(
    "/{order_id}/items",
    response_model=RestockOrderOut,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    order_id: int, payload: RestockItemCreate, db: Session = Depends(get_db)
):
    return RestockOrderController(db).add_item(order_id, payload)


@router.delete("/{order_id}/items/{item_id}", response_model=RestockOrderOut)
def remove_item(order_id: int, item_id: int, db: Session = Depends(get_db)):
    return RestockOrderController(db).remove_item(order_id, item_id)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    RestockOrderController(db).destroy(order_id)
