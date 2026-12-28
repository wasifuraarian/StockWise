"""FastAPI router for Customer Returns (/api/returns)."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.controllers.sale_return_controller import SaleReturnController
from app.core.permissions import HISTORY_VIEWERS, RETURN_PROCESSORS, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.sale_return import ReturnCreate

router = APIRouter(prefix="/returns", tags=["Sales History & Returns"])


@router.get("")
def list_returns(
    sale_id: int | None = Query(default=None, gt=0),
    location_id: int | None = Query(default=None, gt=0),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*HISTORY_VIEWERS, action="view customer returns")),
):
    return SaleReturnController(db).index(
        sale_id=sale_id,
        location_id=location_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        limit=limit,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_return(
    payload: ReturnCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*RETURN_PROCESSORS, action="process customer returns")),
):
    return SaleReturnController(db).store(payload, user)


@router.get("/sale/{sale_id}")
def returnable_lines(
    sale_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*HISTORY_VIEWERS, action="view customer returns")),
):
    return SaleReturnController(db).returnable(sale_id)


@router.get("/{return_id}")
def get_return(
    return_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*HISTORY_VIEWERS, action="view customer returns")),
):
    return SaleReturnController(db).show(return_id)


@router.get("/{return_id}/receipt")
def return_receipt(
    return_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*HISTORY_VIEWERS, action="view return slips")),
):
    return HTMLResponse(content=SaleReturnController(db).receipt_html(return_id))
