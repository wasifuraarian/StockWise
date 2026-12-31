"""Return-to-supplier routes - Feature 20, Mehedi Hasan Somoy.

MVC role: Router. Mounted by routes/fleet.py, so the URLs start with /api/fleet.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.supplier_return_controller import SupplierReturnController
from app.core.permissions import OWNER, WAREHOUSE_MANAGER, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.supplier_return import ReturnCreate, ReturnLookups, ReturnOut, ReturnProductOption

router = APIRouter(
    prefix="/supplier-returns", tags=["Mehedi Hasan Somoy | Returns to Supplier"]
)

can_return = require_roles(OWNER, WAREHOUSE_MANAGER, action="return goods to a supplier")


@router.get("", response_model=list[ReturnOut], dependencies=[Depends(can_return)])
def list_returns(supplier_id: int | None = None, reason: str | None = None, db: Session = Depends(get_db)):
    return SupplierReturnController(db).index(supplier_id=supplier_id, reason=reason)


@router.get("/lookups", response_model=ReturnLookups, dependencies=[Depends(can_return)])
def return_lookups(db: Session = Depends(get_db)):
    return SupplierReturnController(db).lookups()


@router.get("/products", response_model=list[ReturnProductOption], dependencies=[Depends(can_return)])
def returnable_products(supplier_id: int, location_id: int, db: Session = Depends(get_db)):
    return SupplierReturnController(db).products(supplier_id, location_id)


@router.post("", response_model=ReturnOut, status_code=status.HTTP_201_CREATED)
def create_return(payload: ReturnCreate, user: User = Depends(can_return), db: Session = Depends(get_db)):
    return SupplierReturnController(db).store(payload, user)
