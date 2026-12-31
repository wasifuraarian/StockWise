"""Supplier invoice views - Mehedi Hasan Somoy. MVC role: View (API side)."""

from datetime import date
from decimal import Decimal

from app.controllers.supplier_ledger import InvoiceAccount, SupplierAccount
from app.models.supplier_invoice import APPROVED, SupplierInvoice, SupplierPayment
from app.schemas.supplier_invoice import (
    BkashStartOut,
    InvoiceOut,
    PaymentOut,
    PoLineOption,
    PoOption,
    SupplierBalanceOut,
)
from app.views import bind


def render_payment(payment: SupplierPayment) -> dict:
    return bind(PaymentOut, payment)


def render_invoice(invoice: SupplierInvoice, account: InvoiceAccount | None) -> dict:
    out = InvoiceOut.model_validate(invoice)
    if invoice.status == APPROVED and account is not None:
        out = out.model_copy(
            update={
                "payment_status": account.payment_status,
                "paid_amount": account.paid,
                "credit_applied": account.credit_applied,
                "balance": account.balance,
                "is_overdue": account.balance > 0 and invoice.due_date < date.today(),
            }
        )
    return out.model_dump(mode="json")


def render_bkash_start(payment: SupplierPayment, mode: str, checkout_url: str | None) -> dict:
    return BkashStartOut(
        payment=PaymentOut.model_validate(payment), mode=mode, checkout_url=checkout_url
    ).model_dump(mode="json")


def render_po_options(orders: list, billed: dict[int, dict[int, int]]) -> list[dict]:
    rows = []
    for order in orders:
        already = billed.get(order.id, {})
        rows.append(
            PoOption(
                id=order.id,
                po_number=order.po_number,
                status=order.status,
                supplier_id=order.supplier_id,
                supplier_name=order.supplier_name,
                payment_terms=order.payment_terms,
                items=[
                    PoLineOption(
                        product_id=item.product_id,
                        product_name=item.product_name,
                        sku=item.sku,
                        ordered=item.quantity,
                        received=item.received_quantity,
                        already_invoiced=already.get(item.product_id, 0),
                        unit_price=Decimal(item.unit_price),
                    )
                    for item in order.items
                ],
            ).model_dump(mode="json")
        )
    return rows


def render_balance(account: SupplierAccount) -> dict:
    return SupplierBalanceOut(
        supplier_id=account.supplier.id,
        supplier_name=account.supplier.name,
        payment_terms=account.supplier.payment_terms,
        invoiced=account.invoiced,
        paid=account.paid,
        credits=account.credits,
        outstanding=account.outstanding,
        unapplied_credit=account.unapplied_credit,
        pending_review=account.pending_review,
        overdue=account.overdue,
        open_invoices=account.open_invoices,
    ).model_dump(mode="json")
