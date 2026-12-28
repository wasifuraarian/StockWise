"""FastAPI router for staff accounts (/api/staff) - owner only."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.staff_controller import StaffController
from app.core.permissions import STAFF_MANAGERS, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.staff import PasswordReset, StaffCreate, StaffUpdate

router = APIRouter(prefix="/staff", tags=["Shop & Staff Management"])
owner_only = require_roles(*STAFF_MANAGERS, action="manage staff accounts")


@router.get("/options")
def staff_options(db: Session = Depends(get_db), _: User = Depends(owner_only)):
    return StaffController(db).options()


@router.get("")
def list_staff(
    search: str | None = Query(default=None),
    role: str | None = Query(default=None),
    location_id: int | None = Query(default=None, gt=0),
    active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(owner_only),
):
    return StaffController(db).index(
        search=search, role=role, location_id=location_id, active=active
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate, db: Session = Depends(get_db), _: User = Depends(owner_only)
):
    return StaffController(db).store(payload)


@router.patch("/{user_id}")
def update_staff(
    user_id: int,
    payload: StaffUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(owner_only),
):
    return StaffController(db).update(user_id, payload, actor)


@router.post("/{user_id}/reset-password")
def reset_staff_password(
    user_id: int,
    payload: PasswordReset,
    db: Session = Depends(get_db),
    _: User = Depends(owner_only),
):
    return StaffController(db).reset_password(user_id, payload)
