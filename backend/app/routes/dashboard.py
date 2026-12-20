"""FastAPI router for the Supply Chain Dashboard (/api/dashboard)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.controllers.dashboard_controller import SupplyChainController
from app.core.permissions import SUPPLY_CHAIN_VIEWERS, require_roles
from app.database.session import get_db
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["Supply Chain Dashboard"])


@router.get("/supply-chain")
def supply_chain_dashboard(
    days: int = Query(default=90, ge=7, le=730, description="Look-back window in days."),
    location_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(*SUPPLY_CHAIN_VIEWERS, action="view the supply chain dashboard")
    ),
):
    return SupplyChainController(db).overview(days=days, location_id=location_id)
