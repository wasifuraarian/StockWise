"""Supplier invoice, payment and balance routes - Feature 18, Mehedi Hasan Somoy.

MVC role: Router. Mounted by routes/fleet.py, so the URLs start with /api/fleet.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.supplier_invoice_controller import SupplierInvoiceController
from app.core.permissions import OWNER, WAREHOUSE_MANAGER, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.supplier_invoice import (
    BankPaymentIn,
    BkashExecuteIn,
    BkashStartIn,
    BkashStartOut,
    InvoiceCreate,
    InvoiceOut,
    InvoiceReview,
    PaymentOut,
    PoOption,
    SupplierBalanceOut,
)

router = APIRouter(prefix="/invoices", tags=["Mehedi Hasan Somoy | Supplier Invoices & Payments"])
balances_router = APIRouter(
    prefix="/supplier-balances", tags=["Mehedi Hasan Somoy | Supplier Invoices & Payments"]
)

# Warehouse managers record and read invoices; only the owner reviews and pays them.
can_record = require_roles(OWNER, WAREHOUSE_MANAGER, action="work with supplier invoices")
only_owner = require_roles(OWNER, action="review and pay supplier invoices")


@router.get("", response_model=list[InvoiceOut], dependencies=[Depends(can_record)])
def list_invoices(
    status_filter: str | None = Query(default=None, alias="status"),
    supplier_id: int | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    return SupplierInvoiceController(db).index(
        status_filter=status_filter, supplier_id=supplier_id, search=search
    )


@router.get("/purchase-orders", response_model=list[PoOption], dependencies=[Depends(can_record)])
def invoiceable_orders(db: Session = Depends(get_db)):
    return SupplierInvoiceController(db).purchase_orders()


@router.get("/{invoice_id}", response_model=InvoiceOut, dependencies=[Depends(can_record)])
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    return SupplierInvoiceController(db).show(invoice_id)


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate, user: User = Depends(can_record), db: Session = Depends(get_db)
):
    return SupplierInvoiceController(db).store(payload, user)


@router.patch("/{invoice_id}/review", response_model=InvoiceOut)
def review_invoice(
    invoice_id: int, payload: InvoiceReview, user: User = Depends(only_owner), db: Session = Depends(get_db)
):
    return SupplierInvoiceController(db).review(invoice_id, payload, user)


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(can_record)])
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)):
    SupplierInvoiceController(db).destroy(invoice_id)


@router.post("/{invoice_id}/payments/bank", response_model=InvoiceOut)
def pay_by_bank(
    invoice_id: int, payload: BankPaymentIn, user: User = Depends(only_owner), db: Session = Depends(get_db)
):
    return SupplierInvoiceController(db).pay_bank(invoice_id, payload, user)


@router.post("/{invoice_id}/payments/bkash", response_model=BkashStartOut)
def start_bkash(
    invoice_id: int, payload: BkashStartIn, user: User = Depends(only_owner), db: Session = Depends(get_db)
):
    return SupplierInvoiceController(db).bkash_start(invoice_id, payload, user)


@router.post("/payments/{payment_id}/bkash/execute", response_model=PaymentOut)
def execute_bkash(
    payment_id: int, payload: BkashExecuteIn, user: User = Depends(only_owner), db: Session = Depends(get_db)
):
    return SupplierInvoiceController(db).bkash_execute(payment_id, payload, user)


@router.post("/payments/{payment_id}/cancel", response_model=PaymentOut, dependencies=[Depends(only_owner)])
def cancel_bkash(payment_id: int, db: Session = Depends(get_db)):
    return SupplierInvoiceController(db).bkash_cancel(payment_id)


@balances_router.get("", response_model=list[SupplierBalanceOut], dependencies=[Depends(can_record)])
def supplier_balances(db: Session = Depends(get_db)):
    return SupplierInvoiceController(db).balances()


@balances_router.get("/{supplier_id}", dependencies=[Depends(can_record)])
def supplier_statement(supplier_id: int, db: Session = Depends(get_db)):
    return SupplierInvoiceController(db).statement(supplier_id)
