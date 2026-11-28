"""Stock count & adjustment routes.

MVC role: Router. Owned by Md. Wasifur Rahman - "Stock Count & Adjustment".
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.stock_controller import StockController
from app.database.session import get_db
from app.schemas.stock import StockCountCreate, StockCountOut, StockSummary

router = APIRouter(
    prefix="/stock", tags=["Wasifur Rahman | Stock Count & Adjustment"]
)


@router.get("/summary", response_model=StockSummary)
def stock_summary(db: Session = Depends(get_db)):
    return StockController(db).summary()


@router.get("/counts", response_model=list[StockCountOut])
def list_counts(
    product_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return StockController(db).index(product_id=product_id, limit=limit)


@router.post(
    "/counts", response_model=StockCountOut, status_code=status.HTTP_201_CREATED
)
def record_count(payload: StockCountCreate, db: Session = Depends(get_db)):
    """Record a physical count and apply the difference to the stock level."""
    return StockController(db).store(payload)
