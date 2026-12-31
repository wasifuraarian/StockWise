"""Stock count & adjustment routes.

MVC role: Router. Owned by Md. Wasifur Rahman - "Stock Count & Adjustment".
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.stock_controller import StockController
from app.core.permissions import COUNT_APPROVERS, COUNT_RECORDERS, STAFF_ROLES, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.stock import (
    LocationOut,
    StockCountBatch,
    StockCountBatchOut,
    StockCountCreate,
    StockCountOut,
    StockCountReview,
    StockLevelOut,
    StockSummary,
)

router = APIRouter(
    prefix="/stock",
    tags=["Wasifur Rahman | Stock Count & Adjustment"],
    dependencies=[Depends(require_roles(*STAFF_ROLES, action="view stock"))],
)

can_count = require_roles(*COUNT_RECORDERS, action="record a stock count")
can_approve = require_roles(*COUNT_APPROVERS, action="approve or reject stock adjustments")


@router.get("/summary", response_model=StockSummary)
def stock_summary(db: Session = Depends(get_db)):
    return StockController(db).summary()


@router.get("/locations", response_model=list[LocationOut])
def list_locations(db: Session = Depends(get_db)):
    return StockController(db).locations()


@router.get("/levels", response_model=list[StockLevelOut])
def location_levels(
    location_id: int,
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
):
    """The system's recorded quantity of every product at one location."""
    return StockController(db).levels(location_id, search=search)


@router.get("/counts", response_model=list[StockCountOut])
def list_counts(
    product_id: int | None = None,
    location_id: int | None = None,
    status: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return StockController(db).index(
        product_id=product_id, location_id=location_id, status=status, limit=limit
    )


@router.post(
    "/counts", response_model=StockCountOut, status_code=status.HTTP_201_CREATED
)
def record_count(
    payload: StockCountCreate,
    user: User = Depends(can_count),
    db: Session = Depends(get_db),
):
    """Count one product at a location. A difference waits for owner approval."""
    return StockController(db).store(payload, user)


@router.post(
    "/counts/batch", response_model=StockCountBatchOut, status_code=status.HTTP_201_CREATED
)
def record_count_sheet(
    payload: StockCountBatch,
    user: User = Depends(can_count),
    db: Session = Depends(get_db),
):
    """Submit a whole count sheet for one location."""
    return StockController(db).store_batch(payload, user)


@router.post("/counts/{count_id}/approve", response_model=StockCountOut)
def approve_count(
    count_id: int,
    payload: StockCountReview | None = None,
    user: User = Depends(can_approve),
    db: Session = Depends(get_db),
):
    """Owner only: apply the counted difference to the stock level."""
    return StockController(db).approve(count_id, user, payload.note if payload else None)


@router.post("/counts/{count_id}/reject", response_model=StockCountOut)
def reject_count(
    count_id: int,
    payload: StockCountReview,
    user: User = Depends(can_approve),
    db: Session = Depends(get_db),
):
    """Owner only: decline the adjustment; the stock level stays as it is."""
    return StockController(db).reject(count_id, user, payload.note)
