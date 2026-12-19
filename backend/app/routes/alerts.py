"""Low-stock and expiry alert endpoints (MVC Router)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.alert_controller import AlertController, BatchController, ThresholdController
from app.core.permissions import ALERT_VIEWERS, BATCH_EDITORS, THRESHOLD_EDITORS, require_roles
from app.database.session import get_db
from app.schemas.alert import (
    AlertOut,
    BatchCreate,
    BatchOut,
    BatchUpdate,
    ThresholdRow,
    ThresholdSet,
)

router = APIRouter(prefix="/alerts", tags=["Low Stock & Expiry Alerts"])

can_view = require_roles(*ALERT_VIEWERS, action="view alerts")
can_see_setup = require_roles(*BATCH_EDITORS, action="view alert thresholds and batches")
can_set_thresholds = require_roles(*THRESHOLD_EDITORS, action="change alert thresholds")
can_edit_batches = require_roles(*BATCH_EDITORS, action="record batches")


# ---------------------------------------------------------------- inbox
@router.get("", response_model=list[AlertOut], dependencies=[Depends(can_view)])
def list_alerts(
    alert_type: str | None = Query(default=None, max_length=30),
    unread_only: bool = False,
    include_resolved: bool = False,
    db: Session = Depends(get_db),
):
    return AlertController(db).index(alert_type=alert_type, unread_only=unread_only,
                                     include_resolved=include_resolved)


@router.get("/summary", dependencies=[Depends(can_view)])
def alert_summary(db: Session = Depends(get_db)):
    return AlertController(db).overview()


@router.patch("/read-all", dependencies=[Depends(can_view)])
def mark_all_read(db: Session = Depends(get_db)):
    return AlertController(db).mark_all_read()


# ----------------------------------------------------------- thresholds
@router.get("/thresholds", response_model=list[ThresholdRow], dependencies=[Depends(can_see_setup)])
def list_thresholds(location_id: int = Query(gt=0), db: Session = Depends(get_db)):
    return ThresholdController(db).index(location_id)


@router.post("/thresholds", response_model=ThresholdRow, dependencies=[Depends(can_set_thresholds)])
def set_threshold(payload: ThresholdSet, db: Session = Depends(get_db)):
    return ThresholdController(db).upsert(payload)


@router.delete("/thresholds", response_model=ThresholdRow, dependencies=[Depends(can_set_thresholds)])
def clear_threshold(
    location_id: int = Query(gt=0), product_id: int = Query(gt=0), db: Session = Depends(get_db)
):
    return ThresholdController(db).clear(location_id, product_id)


# -------------------------------------------------------------- batches
@router.get("/batches", response_model=list[BatchOut], dependencies=[Depends(can_see_setup)])
def list_batches(
    product_id: int | None = Query(default=None, gt=0),
    location_id: int | None = Query(default=None, gt=0),
    status_filter: str | None = Query(default=None, alias="status", max_length=10),
    db: Session = Depends(get_db),
):
    return BatchController(db).index(product_id=product_id, location_id=location_id, status=status_filter)


@router.post("/batches", response_model=BatchOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(can_edit_batches)])
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    return BatchController(db).store(payload)


@router.patch("/batches/{batch_id}", response_model=BatchOut, dependencies=[Depends(can_edit_batches)])
def update_batch(batch_id: int, payload: BatchUpdate, db: Session = Depends(get_db)):
    return BatchController(db).update(batch_id, payload)


@router.delete("/batches/{batch_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(can_edit_batches)])
def delete_batch(batch_id: int, db: Session = Depends(get_db)):
    BatchController(db).destroy(batch_id)


# ---------------------------------------------------------- single alert
@router.patch("/{alert_id}/read", response_model=AlertOut, dependencies=[Depends(can_view)])
def mark_alert_read(alert_id: int, db: Session = Depends(get_db)):
    return AlertController(db).mark_read(alert_id)
