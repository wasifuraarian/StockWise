"""Supplier account balances - Features 18 and 20, owned by Mehedi Hasan Somoy.

MVC role: controller helper. One place decides what the shop still owes a supplier:

    outstanding = approved invoices - payments made - credit from returns

Credit from returned goods is applied to the supplier's oldest unpaid invoices
first, so every invoice shows its own balance and nothing is counted twice.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.catalog import Supplier
from app.models.supplier_invoice import SupplierInvoice
from app.models.supplier_return import SupplierReturn

ZERO = Decimal("0.00")


@dataclass
class InvoiceAccount:
    paid: Decimal
    credit_applied: Decimal
    balance: Decimal

    @property
    def payment_status(self) -> str:
        if self.balance <= 0:
            return "PAID"
        if self.paid > 0 or self.credit_applied > 0:
            return "PARTIALLY_PAID"
        return "UNPAID"


@dataclass
class SupplierAccount:
    supplier: Supplier
    invoiced: Decimal = ZERO
    paid: Decimal = ZERO
    credits: Decimal = ZERO
    unapplied_credit: Decimal = ZERO  # credit that is bigger than everything owed
    pending_review: Decimal = ZERO
    overdue: Decimal = ZERO
    open_invoices: int = 0
    invoices: dict[int, InvoiceAccount] = field(default_factory=dict)

    @property
    def outstanding(self) -> Decimal:
        """What is still owed. Negative means the supplier owes the shop a credit."""
        return self.invoiced - self.paid - self.credits


def build_accounts(db: Session, supplier_ids: list[int]) -> dict[int, SupplierAccount]:
    """supplier id -> account, for every supplier asked for (even one with no activity)."""
    ids = sorted(set(supplier_ids))
    credits = SupplierReturn.credit_totals(db)
    flagged = SupplierInvoice.flagged_totals(db)
    by_supplier: dict[int, list[SupplierInvoice]] = {sid: [] for sid in ids}
    for invoice in SupplierInvoice.approved_for(db, ids):
        by_supplier[invoice.supplier_id].append(invoice)

    today = date.today()
    accounts: dict[int, SupplierAccount] = {}
    for supplier_id in ids:
        supplier = db.get(Supplier, supplier_id)
        if supplier is None:
            continue
        account = SupplierAccount(supplier=supplier)
        account.credits = Decimal(credits.get(supplier_id, ZERO))
        account.pending_review = Decimal(flagged.get(supplier_id, ZERO))
        credit_left = account.credits
        for invoice in by_supplier[supplier_id]:  # oldest first
            paid = invoice.paid_amount
            remaining = max(invoice.total_amount - paid, ZERO)
            applied = min(remaining, credit_left)
            credit_left -= applied
            line = InvoiceAccount(paid=paid, credit_applied=applied, balance=remaining - applied)
            account.invoices[invoice.id] = line
            account.invoiced += invoice.total_amount
            account.paid += paid
            if line.balance > 0:
                account.open_invoices += 1
                if invoice.due_date < today:
                    account.overdue += line.balance
        account.unapplied_credit = credit_left
        accounts[supplier_id] = account
    return accounts
