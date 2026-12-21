"""FastAPI router for the cross-location inventory view (/api/inventory)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.controllers.inventory_controller import InventoryController
from app.core.permissions import INVENTORY_VIEWERS, require_roles
from app.database.session import get_db
from app.models.user import User

router = APIRouter(prefix="/inventory", tags=["Cross-location Inventory"])


@router.get("/overview")
def inventory_overview(
    search: str | None = Query(default=None),
    only: str | None = Query(default=None, description="low, out or in_transit"),
    limit: int = Query(default=500, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*INVENTORY_VIEWERS, action="view inventory across locations")),
):
    return InventoryController(db).overview(search=search, only=only, limit=limit)
