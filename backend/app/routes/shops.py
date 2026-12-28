"""FastAPI router for shop branches (/api/shops) - owner only."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.shop_controller import ShopController
from app.core.permissions import STAFF_MANAGERS, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.staff import ShopCreate, ShopUpdate

router = APIRouter(prefix="/shops", tags=["Shop & Staff Management"])
owner_only = require_roles(*STAFF_MANAGERS, action="manage shops")


@router.get("")
def list_shops(db: Session = Depends(get_db), _: User = Depends(owner_only)):
    return ShopController(db).index()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_shop(payload: ShopCreate, db: Session = Depends(get_db), _: User = Depends(owner_only)):
    return ShopController(db).store(payload)


@router.patch("/{location_id}")
def update_shop(
    location_id: int,
    payload: ShopUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(owner_only),
):
    return ShopController(db).update(location_id, payload)
