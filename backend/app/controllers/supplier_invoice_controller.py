"""Supplier invoice controller - Feature 18, owned by Mehedi Hasan Somoy.

MVC role: Controller. Business rules for recording and checking supplier
invoices, reviewing the ones with a mismatch, and paying the approved ones by
bank transfer or bKash.
"""

import re
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.controllers.supplier_ledger import InvoiceAccount, SupplierAccount, build_accounts
from app.core.bkash import COMPLETED as GATEWAY_DONE
from app.core.bkash import FAILED as GATEWAY_FAILED
from app.core.bkash import get_gateway, valid_wallet
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.catalog import Supplier
from app.models.product import Product
from app.models.purchase_order import PurchaseOrder
from app.models.supplier_invoice import (
    APPROVED,
    BANK_TRANSFER,
    BKASH,
    COMPLETED,
    FAILED,
    FLAGGED,
    PENDING,
    REJECTED,
    SupplierInvoice,
    SupplierInvoiceItem,
    SupplierPayment,
)
from app.models.supplier_return import SupplierReturn
from app.models.user import User
from app.schemas.supplier_invoice import (
    BankPaymentIn,
    BkashExecuteIn,
    BkashStartIn,
    InvoiceCreate,
    InvoiceReview,
)
from app.views.supplier_invoice_view import (
    render_balance,
    render_bkash_start,
    render_invoice,
    render_payment,
    render_po_options,
)
from app.views.supplier_return_view import render_returns

INVOICABLE_ORDER_STATUSES = ("SENT", "PARTIALLY_RECEIVED", "RECEIVED")
MAX_TOTAL = Decimal("9999999999.99")


def _money(value) -> str:
    return f"{Decimal(value):,.2f}"


def _terms_days(terms: str | None) -> int:
    """'Net 30' -> 30; 'Cash on Delivery' -> 0."""
    found = re.search(r"(\d+)", terms or "")
    return int(found.group(1)) if found else 0


class SupplierInvoiceController:
    def __init__(self, db: Session, gateway=None) -> None:
        self.db = db
        self._gateway = gateway

    @property
    def gateway(self):
        if self._gateway is None:
            self._gateway = get_gateway()
        return self._gateway

    # ------------------------------------------------------------------ #
    # Reading
    # ------------------------------------------------------------------ #
    def purchase_orders(self) -> list[dict]:
        """GET .../invoices/purchase-orders - the orders an invoice can be recorded against."""
        orders: list[PurchaseOrder] = []
        for status in INVOICABLE_ORDER_STATUSES:
            orders += PurchaseOrder.all(self.db, status_filter=status, limit=100)
        orders.sort(key=lambda order: order.id, reverse=True)
        billed = {order.id: SupplierInvoice.billed_quantities(self.db, order.id) for order in orders}
        return render_po_options(orders, billed)

    def index(self, *, status_filter=None, supplier_id=None, search=None) -> list[dict]:
        invoices = SupplierInvoice.all(
            self.db, status_filter=status_filter, supplier_id=supplier_id, search=search
        )
        return self._render_many(invoices)

    def show(self, invoice_id: int) -> dict:
        return self._render_many([self._invoice(invoice_id)])[0]

    # ------------------------------------------------------------------ #
    # Recording and automatic checking
    # ------------------------------------------------------------------ #
    def store(self, payload: InvoiceCreate, user: User) -> dict:
        """Record a supplier's bill and check it against the order and the goods received."""
        order = PurchaseOrder.find_for_update(self.db, payload.purchase_order_id)
        if order is None:
            raise NotFoundError("Purchase order was not found")
        if order.status not in INVOICABLE_ORDER_STATUSES:
            raise ConflictError(
                f"{order.po_number} is {order.status.replace('_', ' ').lower()}; "
                "only an order that was sent to the supplier can be invoiced."
            )
        if payload.invoice_date > date.today():
            raise ValidationError("The invoice date cannot be in the future")
        number = payload.supplier_invoice_number
        if SupplierInvoice.number_taken(self.db, order.supplier_id, number):
            raise ConflictError(f"Invoice '{number}' from {order.supplier_name} is already recorded")

        ids = [line.product_id for line in payload.items]
        if len(set(ids)) != len(ids):
            raise ValidationError("Each product can appear only once on an invoice")
        products = {pid: Product.find(self.db, pid) for pid in ids}
        if any(product is None for product in products.values()):
            raise ValidationError("An invoice line refers to a product that does not exist")

        lines = [
            (line.product_id, line.quantity, Decimal(line.unit_price).quantize(Decimal("0.01")))
            for line in payload.items
        ]
        total = sum((price * qty for _, qty, price in lines), Decimal("0.00"))
        if total <= 0:
            raise ValidationError("The invoice total must be greater than zero")
        if total > MAX_TOTAL:
            raise ValidationError("The invoice total is too large")

        items, notes = self._verify(order, lines, products)
        due = payload.invoice_date + timedelta(
            days=_terms_days(order.payment_terms or order.supplier.payment_terms)
        )
        flagged = bool(notes)
        invoice = SupplierInvoice(
            invoice_number=SupplierInvoice.next_number(self.db, SupplierInvoice.invoice_number, "SINV"),
            supplier_invoice_number=number,
            supplier_id=order.supplier_id,
            purchase_order_id=order.id,
            po_number=order.po_number,
            invoice_date=payload.invoice_date,
            due_date=due,
            total_amount=total,
            status=FLAGGED if flagged else APPROVED,
            discrepancy_summary="\n".join(notes) if flagged else None,
            notes=payload.notes,
            created_by=user.full_name[:80],
            items=items,
        )
        if not flagged:
            invoice.reviewed_by = "Automatic check"
            invoice.reviewed_at = datetime.now()
            invoice.review_note = "Matches the purchase order and the goods received"
        self.db.add(invoice)
        self.db.commit()
        self.db.refresh(invoice)
        return self.show(invoice.id)

    def review(self, invoice_id: int, payload: InvoiceReview, user: User) -> dict:
        """The owner accepts or rejects an invoice the check flagged."""
        invoice = SupplierInvoice.find_for_update(self.db, invoice_id)
        if invoice is None:
            raise NotFoundError("Invoice was not found")
        if invoice.status != FLAGGED:
            raise ConflictError("Only a flagged invoice can be reviewed")
        invoice.status = APPROVED if payload.decision == "APPROVE" else REJECTED
        invoice.reviewed_by = user.full_name[:80]
        invoice.reviewed_at = datetime.now()
        invoice.review_note = payload.note
        self.db.commit()
        return self.show(invoice.id)

    def destroy(self, invoice_id: int) -> None:
        """Remove a rejected invoice (so a corrected bill can be recorded again)."""
        invoice = SupplierInvoice.find_for_update(self.db, invoice_id)
        if invoice is None:
            raise NotFoundError("Invoice was not found")
        if invoice.status != REJECTED:
            raise ConflictError("Only a rejected invoice can be deleted")
        invoice.delete(self.db)

    # ------------------------------------------------------------------ #
    # Payments
    # ------------------------------------------------------------------ #
    def pay_bank(self, invoice_id: int, payload: BankPaymentIn, user: User) -> dict:
        """Record a bank transfer the owner has made."""
        invoice = self._payable(invoice_id)
        amount = self._check_amount(invoice, payload.amount)
        payment = self._new_payment(
            invoice, amount, BANK_TRANSFER, COMPLETED, user,
            reference=payload.reference, bank_name=payload.bank_name,
        )
        payment.paid_at = datetime.now()
        self.db.commit()
        self.db.refresh(payment)
        return self.show(invoice.id)

    def bkash_start(self, invoice_id: int, payload: BkashStartIn, user: User) -> dict:
        """Step 1 of bKash: ask the gateway for a payment (it stays PENDING until executed)."""
        wallet = payload.wallet_number.strip()
        if not valid_wallet(wallet):
            raise ValidationError("Enter a valid bKash number: 11 digits starting with 01")
        invoice = self._payable(invoice_id)
        amount = self._check_amount(invoice, payload.amount)
        checkout = self.gateway.create_payment(
            amount=amount, reference=invoice.invoice_number, wallet=wallet
        )
        for old in invoice.payments:  # only one open attempt per invoice
            if old.method == BKASH and old.status == PENDING:
                old.status, old.failure_reason = FAILED, "Replaced by a newer attempt"
        payment = self._new_payment(
            invoice, amount, BKASH, PENDING, user,
            wallet_number=wallet, gateway_payment_id=checkout.payment_id,
        )
        self.db.commit()
        self.db.refresh(payment)
        return render_bkash_start(payment, self.gateway.mode, checkout.checkout_url)

    def bkash_execute(self, payment_id: int, payload: BkashExecuteIn, user: User) -> dict:
        """Step 2 of bKash: the owner confirmed on bKash, so complete the payment."""
        payment = SupplierPayment.find_for_update(self.db, payment_id)
        if payment is None or payment.method != BKASH:
            raise NotFoundError("bKash payment was not found")
        if payment.status != PENDING:
            raise ConflictError(f"This payment is already {payment.status.lower()}")
        invoice = SupplierInvoice.find_for_update(self.db, payment.invoice_id)
        if invoice.status != APPROVED or payment.amount > self._balance(invoice):
            payment.status = FAILED
            payment.failure_reason = "The invoice balance changed, so this payment was cancelled"
            self.db.commit()
            raise ConflictError(payment.failure_reason)

        outcome = self.gateway.execute_payment(payment.gateway_payment_id, pin=payload.pin)
        if outcome.status == GATEWAY_DONE:
            payment.status, payment.reference = COMPLETED, outcome.trx_id
            payment.paid_at = datetime.now()
        elif outcome.status == GATEWAY_FAILED:
            payment.status, payment.failure_reason = FAILED, outcome.message[:255]
        else:
            raise ValidationError(outcome.message)  # not finished: the payment stays PENDING
        self.db.commit()
        self.db.refresh(payment)
        return render_payment(payment)

    def bkash_cancel(self, payment_id: int) -> dict:
        payment = SupplierPayment.find_for_update(self.db, payment_id)
        if payment is None or payment.method != BKASH:
            raise NotFoundError("bKash payment was not found")
        if payment.status != PENDING:
            raise ConflictError(f"This payment is already {payment.status.lower()}")
        payment.status, payment.failure_reason = FAILED, "Cancelled before confirming"
        self.db.commit()
        self.db.refresh(payment)
        return render_payment(payment)

    # ------------------------------------------------------------------ #
    # Supplier balances
    # ------------------------------------------------------------------ #
    def balances(self) -> list[dict]:
        """GET .../supplier-balances - what the shop still owes each supplier."""
        ids = SupplierInvoice.supplier_ids_with_invoices(self.db) | set(SupplierReturn.credit_totals(self.db))
        accounts = build_accounts(self.db, list(ids))
        rows = sorted(accounts.values(), key=lambda a: (-a.outstanding, a.supplier.name))
        return [render_balance(account) for account in rows]

    def statement(self, supplier_id: int) -> dict:
        """One supplier's invoices, payments and returns with the running balance."""
        supplier = Supplier.find(self.db, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier was not found")
        account = build_accounts(self.db, [supplier_id])[supplier_id]
        invoices = SupplierInvoice.all(self.db, supplier_id=supplier_id, limit=500)
        return {
            "balance": render_balance(account),
            "invoices": [render_invoice(i, account.invoices.get(i.id)) for i in invoices],
            "returns": render_returns(SupplierReturn.for_supplier(self.db, supplier_id)),
        }

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _invoice(self, invoice_id: int) -> SupplierInvoice:
        invoice = SupplierInvoice.find(self.db, invoice_id)
        if invoice is None:
            raise NotFoundError("Invoice was not found")
        return invoice

    def _render_many(self, invoices: list[SupplierInvoice]) -> list[dict]:
        accounts = build_accounts(self.db, [invoice.supplier_id for invoice in invoices])
        return [
            render_invoice(invoice, accounts[invoice.supplier_id].invoices.get(invoice.id))
            for invoice in invoices
        ]

    def _balance(self, invoice: SupplierInvoice) -> Decimal:
        account: SupplierAccount = build_accounts(self.db, [invoice.supplier_id])[invoice.supplier_id]
        line: InvoiceAccount | None = account.invoices.get(invoice.id)
        return line.balance if line else Decimal("0.00")

    def _payable(self, invoice_id: int) -> SupplierInvoice:
        invoice = SupplierInvoice.find_for_update(self.db, invoice_id)
        if invoice is None:
            raise NotFoundError("Invoice was not found")
        if invoice.status != APPROVED:
            raise ConflictError("Only an approved invoice can be paid")
        return invoice

    def _check_amount(self, invoice: SupplierInvoice, amount: Decimal) -> Decimal:
        amount = Decimal(amount).quantize(Decimal("0.01"))
        balance = self._balance(invoice)
        if balance <= 0:
            raise ConflictError("This invoice has nothing left to pay")
        if amount > balance:
            raise ValidationError(f"The amount is more than the {_money(balance)} still owed on this invoice")
        return amount

    def _new_payment(self, invoice, amount, method, status, user, **extra) -> SupplierPayment:
        payment = SupplierPayment(
            payment_number=SupplierPayment.next_number(self.db, SupplierPayment.payment_number, "PAY"),
            invoice_id=invoice.id,
            supplier_id=invoice.supplier_id,
            amount=amount,
            method=method,
            status=status,
            paid_by=user.full_name[:80],
            **extra,
        )
        invoice.payments.append(payment)
        self.db.flush()
        return payment

    def _verify(self, order: PurchaseOrder, lines: list[tuple], products: dict):
        """Compare every invoice line with the order and the goods received."""
        on_order = {item.product_id: item for item in order.items}
        billed = SupplierInvoice.billed_quantities(self.db, order.id)
        items, notes = [], []
        for product_id, quantity, price in lines:
            line = on_order.get(product_id)
            issues: list[str] = []
            if line is None:
                issues.append(f"Not on purchase order {order.po_number}")
            else:
                before = billed.get(product_id, 0)
                if before + quantity > line.received_quantity:
                    if before:
                        issues.append(
                            f"{quantity} billed here plus {before} already invoiced is more than "
                            f"the {line.received_quantity} received"
                        )
                    else:
                        issues.append(f"Billed {quantity} but only {line.received_quantity} received")
                if price != Decimal(line.unit_price):
                    issues.append(f"Price {_money(price)} differs from the order price {_money(line.unit_price)}")
            issue = "; ".join(issues)[:255] or None
            if issue:
                notes.append(f"{products[product_id].name}: {issue}")
            items.append(
                SupplierInvoiceItem(
                    product_id=product_id,
                    quantity=quantity,
                    unit_price=price,
                    po_quantity=line.quantity if line else 0,
                    received_quantity=line.received_quantity if line else 0,
                    po_unit_price=Decimal(line.unit_price) if line else None,
                    issue=issue,
                )
            )
        return items, notes
