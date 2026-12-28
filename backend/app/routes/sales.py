"""FastAPI router for POS Billing (/api/sales)."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.controllers.sale_controller import SaleController
from app.core.permissions import POS_OPERATORS, POS_VIEWERS, POS_VOIDERS, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.sale import SaleCreate, SaleEmailRequest, SaleVoidRequest

router = APIRouter(prefix="/sales", tags=["POS Billing"])


@router.get("/config")
def pos_config(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="access POS billing")),
):
    return SaleController(db).config()


@router.get("/me")
def current_user_info(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*POS_VIEWERS, action="access the shop screens")),
):
    """Who is signed in and with which role (the pages use this to show the right buttons)."""
    return SaleController(db).me(user)


@router.get("/products")
def pos_products(
    location_id: int | None = Query(default=None, gt=0),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="browse POS products")),
):
    return SaleController(db).products(location_id=location_id, search=search)


@router.get("/summary")
def sales_summary(
    location_id: int | None = Query(default=None, gt=0),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="view sales summary")),
):
    return SaleController(db).summary(
        location_id=location_id, date_from=date_from, date_to=date_to
    )


@router.get("/cashiers")
def sale_cashiers(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="view sales history")),
):
    """People who have rung up sales (the cashier filter in Sales History)."""
    return SaleController(db).cashiers()


@router.get("")
def list_sales(
    location_id: int | None = Query(default=None, gt=0),
    status_filter: str | None = Query(default=None, alias="status"),
    payment_method: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    cashier_user_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="view sales history")),
):
    return SaleController(db).index(
        location_id=location_id,
        status=status_filter,
        payment_method=payment_method,
        date_from=date_from,
        date_to=date_to,
        search=search,
        cashier_user_id=cashier_user_id,
        limit=limit,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_sale(
    payload: SaleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*POS_OPERATORS, action="ring up sales")),
):
    return SaleController(db).store(payload, user)


@router.get("/{sale_id}")
def get_sale(
    sale_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="view sales")),
):
    return SaleController(db).show(sale_id)


@router.get("/{sale_id}/receipt")
def get_receipt(
    sale_id: int,
    format: str = Query(default="json"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_VIEWERS, action="view receipts")),
):
    controller = SaleController(db)
    if format.lower() == "html":
        return HTMLResponse(content=controller.receipt_html(sale_id))
    return controller.receipt(sale_id)


@router.post("/{sale_id}/email-receipt")
def email_receipt(
    sale_id: int,
    payload: SaleEmailRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*POS_OPERATORS, action="send email receipts")),
):
    return SaleController(db).email_receipt(sale_id, payload)


@router.post("/{sale_id}/void")
def void_sale(
    sale_id: int,
    payload: SaleVoidRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*POS_VOIDERS, action="void sales")),
):
    return SaleController(db).void(sale_id, payload, user)
