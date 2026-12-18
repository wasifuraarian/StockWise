"""Low-stock and expiry alert endpoints (MVC Router)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.controllers.alert_controller import AlertController
from app.database.session import get_db
from app.schemas.alert import AlertOut

router = APIRouter(prefix="/alerts", tags=["Low Stock & Expiry Alerts"])


@router.get("", response_model=list[AlertOut])
def list_alerts(
    alert_type: str | None = Query(default=None, max_length=30),
    unread_only: bool = False,
    include_resolved: bool = False,
    db: Session = Depends(get_db),
):
    return AlertController(db).index(alert_type=alert_type, unread_only=unread_only,
                                     include_resolved=include_resolved)


@router.get("/summary")
def alert_summary(db: Session = Depends(get_db)):
    return AlertController(db).overview()


@router.patch("/read-all")
def mark_all_read(db: Session = Depends(get_db)):
    return AlertController(db).mark_all_read()


@router.patch("/{alert_id}/read", response_model=AlertOut)
def mark_alert_read(alert_id: int, db: Session = Depends(get_db)):
    return AlertController(db).mark_read(alert_id)
