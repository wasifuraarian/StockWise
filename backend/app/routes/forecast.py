"""FastAPI router for Demand Forecasting & Reorder Suggestions (/api/forecast)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.controllers.forecast_controller import ForecastController
from app.core.permissions import FORECAST_VIEWERS, require_roles
from app.database.session import get_db
from app.models.user import User

router = APIRouter(prefix="/forecast", tags=["Demand Forecast"])


@router.get("")
def get_forecast(
    location_id: int | None = Query(default=None, gt=0),
    lookback_days: int | None = Query(default=None, ge=7, le=180),
    lead_time_days: int | None = Query(default=None, ge=1, le=90),
    safety_stock_days: int | None = Query(default=None, ge=0, le=60),
    urgency: str | None = Query(default=None),
    search: str | None = Query(default=None),
    only_reorder: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*FORECAST_VIEWERS, action="view demand forecasts")),
):
    return ForecastController(db).index(
        location_id=location_id,
        lookback_days=lookback_days,
        lead_time_days=lead_time_days,
        safety_stock_days=safety_stock_days,
        urgency=urgency,
        search=search,
        only_reorder=only_reorder,
    )


@router.get("/products/{product_id}")
def get_product_forecast(
    product_id: int,
    location_id: int | None = Query(default=None, gt=0),
    lookback_days: int | None = Query(default=None, ge=7, le=180),
    lead_time_days: int | None = Query(default=None, ge=1, le=90),
    safety_stock_days: int | None = Query(default=None, ge=0, le=60),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*FORECAST_VIEWERS, action="view demand forecasts")),
):
    return ForecastController(db).product_detail(
        product_id,
        location_id=location_id,
        lookback_days=lookback_days,
        lead_time_days=lead_time_days,
        safety_stock_days=safety_stock_days,
    )
