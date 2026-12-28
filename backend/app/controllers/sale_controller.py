"""POS Billing controller.

MVC role: Controller. Atomic checkout, stock deduction per location, server-side VAT,
discount limits for cashiers, split payments (Cash/Card/Mobile), printable receipts,
optional SMTP email receipts, and void reversals.
"""

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.mailer import send_receipt_email
from app.core.permissions import ForbiddenError
from app.core.product_helpers import (
    brand_name,
    category_name,
    expiry_info,
    location_qty_map,
    lock_products,
    query_active_products,
    unit_symbol,
)
from app.models.alert import Alert
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.sale import Sale, SaleItem, SalePayment
from app.models.sale_return import SaleReturn
from app.models.user import User
from app.schemas.sale import SaleCreate, SaleEmailRequest, SaleVoidRequest
from app.views.sale_view import (
    render_receipt,
    render_receipt_html,
    render_receipt_text,
    render_sale,
    render_sales,
)

TWO_DP = Decimal("0.01")
SUMMARY_SALE_LIMIT = 20000


def _q2(val: Decimal | float | int | str) -> Decimal:
    return Decimal(str(val)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def compute_sale_totals(
    *,
    line_totals: list[Decimal],
    discount_type: str,
    discount_value: Decimal,
    vat_rate: Decimal,
) -> dict[str, Decimal]:
    """Pure Decimal billing math shared by controller and unit tests."""
    subtotal = _q2(sum(line_totals, Decimal("0.00")))
    if discount_type == "NONE":
        discount_amount = Decimal("0.00")
        discount_value = Decimal("0.00")
    elif discount_type == "AMOUNT":
        discount_value = _q2(discount_value)
        if discount_value > subtotal:
            raise ValidationError("Discount amount cannot exceed the subtotal.")
        discount_amount = discount_value
    elif discount_type == "PERCENT":
        discount_value = _q2(discount_value)
        if discount_value > Decimal("100"):
            raise ValidationError("Discount percentage cannot exceed 100%.")
        discount_amount = _q2(subtotal * discount_value / Decimal("100"))
    else:
        raise ValidationError("discount_type must be NONE, AMOUNT, or PERCENT.")

    taxable_amount = _q2(max(Decimal("0.00"), subtotal - discount_amount))
    vat_rate = _q2(vat_rate)
    vat_amount = _q2(taxable_amount * vat_rate / Decimal("100"))
    total_amount = _q2(taxable_amount + vat_amount)
    return {
        "subtotal": subtotal,
        "discount_value": discount_value,
        "discount_amount": discount_amount,
        "taxable_amount": taxable_amount,
        "vat_rate": vat_rate,
        "vat_amount": vat_amount,
        "total_amount": total_amount,
    }


def _role(user: User) -> str:
    return (getattr(user, "role", None) or "CASHIER").upper()


class SaleController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read & Config
    # ------------------------------------------------------------------ #
    def me(self, user: User) -> dict:
        """GET /api/sales/me - who is signed in and which role the pages should assume."""
        return {
            "id": user.id,
            "full_name": user.full_name,
            "role": _role(user),
            "location_id": user.location_id,
            "location_name": user.location_name,
        }

    def config(self) -> dict:
        locations = Location.ensure_defaults(self.db)
        return {
            "shop_name": settings.shop_name,
            "shop_address": settings.shop_address,
            "shop_phone": settings.shop_phone,
            "vat_default_percent": float(_q2(settings.vat_default_percent)),
            "cashier_max_discount_percent": float(_q2(settings.cashier_max_discount_percent)),
            "currency_symbol": settings.currency_symbol or "৳",
            "smtp_configured": settings.smtp_configured,
            "locations": [
                {
                    "id": loc.id,
                    "name": loc.name,
                    "kind": loc.kind,
                    "is_primary": loc.is_primary,
                }
                for loc in locations
            ],
        }

    def products(
        self,
        *,
        location_id: int | None = None,
        search: str | None = None,
    ) -> list[dict]:
        """Active products enriched with available stock at the selected location."""
        locations = Location.ensure_defaults(self.db)
        location = (
            self._location(location_id)
            if location_id is not None
            else next((loc for loc in locations if loc.is_primary), locations[0])
        )
        items = query_active_products(self.db, search=search)
        qty_map = location_qty_map(self.db, location, items)
        result = []
        for p in items:
            exp_status, days_left = expiry_info(p)
            result.append(
                {
                    "id": p.id,
                    "sku": p.sku,
                    "barcode": getattr(p, "barcode", None),
                    "name": p.name,
                    "category_name": category_name(p),
                    "brand_name": brand_name(p),
                    "unit_symbol": unit_symbol(p),
                    "selling_price": float(_q2(p.selling_price)),
                    "cost_price": float(_q2(p.cost_price)),
                    "location_stock": qty_map.get(p.id, 0),
                    "total_stock": p.stock_quantity,
                    "reorder_level": p.reorder_level,
                    "expiry_status": exp_status,
                    "days_to_expiry": days_left,
                }
            )
        return result

    def index(
        self,
        *,
        location_id: int | None = None,
        status: str | None = None,
        payment_method: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
        cashier_user_id: int | None = None,
        limit: int = 100,
    ) -> list[dict]:
        sales = Sale.listing(
            self.db,
            location_id=location_id,
            status=status,
            payment_method=payment_method,
            date_from=date_from,
            date_to=date_to,
            search=search,
            cashier_user_id=cashier_user_id,
            limit=limit,
        )
        return self._with_returns(render_sales(sales))

    def cashiers(self) -> list[dict]:
        """People who have rung up sales - feeds the 'cashier' filter of Sales History."""
        return [{"id": uid, "name": name} for uid, name in Sale.cashiers(self.db)]

    def show(self, sale_id: int) -> dict:
        return self._with_returns([render_sale(self._sale(sale_id))])[0]

    def receipt(self, sale_id: int) -> dict:
        return render_receipt(self._sale(sale_id))

    def receipt_html(self, sale_id: int) -> str:
        return render_receipt_html(self._sale(sale_id))

    def summary(
        self,
        *,
        location_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict:
        start = date_from or date.today()
        end = date_to or date.today()
        sales = Sale.listing(
            self.db,
            location_id=location_id,
            date_from=start,
            date_to=end,
            limit=SUMMARY_SALE_LIMIT,
        )
        completed = [s for s in sales if s.status == "COMPLETED"]
        voided = [s for s in sales if s.status == "VOIDED"]

        gross = sum((Decimal(str(s.subtotal)) for s in completed), Decimal("0.00"))
        discounts = sum((Decimal(str(s.discount_amount)) for s in completed), Decimal("0.00"))
        vat = sum((Decimal(str(s.vat_amount)) for s in completed), Decimal("0.00"))
        revenue = sum((Decimal(str(s.total_amount)) for s in completed), Decimal("0.00"))
        cogs = Decimal("0.00")
        by_method: dict[str, Decimal] = {
            "CASH": Decimal("0.00"),
            "CARD": Decimal("0.00"),
            "MOBILE": Decimal("0.00"),
        }
        for s in completed:
            for item in s.items:
                cogs += Decimal(str(item.cost_price)) * item.quantity
            # Attribute net collected amount per method (subtract cash change from CASH).
            change = Decimal(str(s.change_due))
            for p in s.payments:
                amt = Decimal(str(p.amount))
                if p.method == "CASH" and change > 0:
                    deduct = min(amt, change)
                    amt -= deduct
                    change -= deduct
                by_method[p.method] = by_method.get(p.method, Decimal("0.00")) + amt

        estimated_profit = (revenue - vat) - cogs
        returns_count, refunded = SaleReturn.summary_between(
            self.db, start, end, location_id=location_id
        )
        return {
            "returns_count": returns_count,
            "refunded_amount": float(_q2(refunded)),
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
            "sales_count": len(completed),
            "voided_count": len(voided),
            "truncated": len(sales) >= SUMMARY_SALE_LIMIT,
            "gross_subtotal": float(_q2(gross)),
            "total_discount": float(_q2(discounts)),
            "total_vat": float(_q2(vat)),
            "net_revenue": float(_q2(revenue)),
            "estimated_cogs": float(_q2(cogs)),
            "estimated_profit": float(_q2(estimated_profit)),
            "by_payment_method": {k: float(_q2(v)) for k, v in by_method.items()},
            "currency_symbol": settings.currency_symbol or "৳",
        }

    # ------------------------------------------------------------------ #
    # Checkout, email receipt, void
    # ------------------------------------------------------------------ #
    def store(self, payload: SaleCreate, user: User) -> dict:
        """POST /api/sales - ring up a bill.

        Invoice numbers are generated from the table, so two simultaneous checkouts can
        collide on the UNIQUE constraint. The whole checkout is simply retried with a
        fresh number (nothing was committed), instead of failing with a 500.
        """
        for attempt in range(3):
            try:
                return self._store_once(payload, user)
            except IntegrityError:
                self.db.rollback()
                if attempt == 2:
                    raise ConflictError(
                        "Could not allocate a unique invoice number. Please press Complete Sale again."
                    )
        raise ConflictError("Checkout failed. Please try again.")  # pragma: no cover

    def _store_once(self, payload: SaleCreate, user: User) -> dict:
        location = self._location(payload.location_id)

        product_ids = [item.product_id for item in payload.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("Duplicate product in cart. Merge quantities into one line.")

        if payload.send_email_receipt and not payload.customer_email:
            raise ValidationError("Enter a customer email address to send an email receipt.")

        # Lock the products so two cashiers cannot both sell the last unit.
        lock_products(self.db, product_ids)

        sale_items: list[SaleItem] = []
        line_totals: list[Decimal] = []
        stock_updates: list[tuple[Product, int]] = []
        gross_total = Decimal("0.00")
        line_discount_total = Decimal("0.00")

        for entry in payload.items:
            product = Product.find(self.db, entry.product_id)
            if product is None:
                raise NotFoundError(f"Product #{entry.product_id} was not found.")
            if not product.is_active:
                raise ConflictError(f"Product '{product.name}' is inactive and cannot be sold.")
            available = LocationStock.quantity_at(self.db, product, location)
            if available < entry.quantity:
                raise ConflictError(
                    f"Insufficient stock for '{product.name}' at {location.name}: "
                    f"available {available} (company total {product.stock_quantity}), "
                    f"requested {entry.quantity}."
                )
            unit_price = _q2(product.selling_price)
            gross_line = _q2(unit_price * entry.quantity)
            line_discount = _q2(entry.line_discount)
            if line_discount > gross_line:
                raise ValidationError(
                    f"Line discount for '{product.name}' cannot exceed {gross_line}."
                )
            net_line = _q2(gross_line - line_discount)
            gross_total += gross_line
            line_discount_total += line_discount
            line_totals.append(net_line)
            sale_items.append(
                SaleItem(
                    product_id=product.id,
                    product_name=product.name[:120],
                    sku=product.sku[:40],
                    unit_symbol=unit_symbol(product),
                    quantity=entry.quantity,
                    unit_price=unit_price,
                    cost_price=_q2(product.cost_price),
                    line_discount=line_discount,
                    line_total=net_line,
                )
            )
            stock_updates.append((product, entry.quantity))

        # VAT always comes from the server setting - never from the browser.
        vat_rate = _q2(settings.vat_default_percent)
        totals = compute_sale_totals(
            line_totals=line_totals,
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            vat_rate=vat_rate,
        )

        # Cashiers have a discount ceiling; managers and the owner do not.
        if _role(user) == "CASHIER" and gross_total > 0:
            allowed_pct = _q2(settings.cashier_max_discount_percent)
            given_pct = (line_discount_total + totals["discount_amount"]) * Decimal("100") / gross_total
            if given_pct > allowed_pct:
                raise ForbiddenError(
                    f"Cashiers can give at most {allowed_pct}% discount on a bill "
                    f"(this bill has {_q2(given_pct)}%). Ask a shop manager to ring it up."
                )

        # ---- payments ----
        amount_paid = _q2(sum((_q2(p.amount) for p in payload.payments), Decimal("0.00")))
        symbol = settings.currency_symbol or "৳"
        if amount_paid < totals["total_amount"]:
            shortfall = _q2(totals["total_amount"] - amount_paid)
            raise ValidationError(f"Payment is short by {symbol}{shortfall:.2f}.")
        change_due = _q2(amount_paid - totals["total_amount"])
        cash_tendered = _q2(
            sum((_q2(p.amount) for p in payload.payments if p.method == "CASH"), Decimal("0.00"))
        )
        # Change can only be handed back out of the cash that was actually tendered.
        if change_due > cash_tendered:
            raise ValidationError(
                "Card or mobile payments cannot exceed the amount due. "
                "Reduce the card/mobile amount so any change comes out of the cash tendered."
            )

        payments = [
            SalePayment(method=p.method, amount=_q2(p.amount), reference=p.reference)
            for p in payload.payments
        ]

        # Deduct stock inside the same transaction as the sale itself.
        for product, qty in stock_updates:
            LocationStock.apply_delta(self.db, product, location, -qty)

        sale = Sale(
            invoice_number=Sale.next_number(self.db, Sale.invoice_number, "INV"),
            location_id=location.id,
            cashier_user_id=user.id,
            cashier_name=user.full_name[:120],
            customer_name=payload.customer_name,
            customer_phone=payload.customer_phone,
            customer_email=payload.customer_email,
            status="COMPLETED",
            subtotal=totals["subtotal"],
            discount_type=payload.discount_type,
            discount_value=totals["discount_value"],
            discount_amount=totals["discount_amount"],
            taxable_amount=totals["taxable_amount"],
            vat_rate=totals["vat_rate"],
            vat_amount=totals["vat_amount"],
            total_amount=totals["total_amount"],
            amount_paid=amount_paid,
            change_due=change_due,
            notes=payload.notes,
            items=sale_items,
            payments=payments,
        )
        self.db.add(sale)
        self.db.commit()
        self.db.refresh(sale)

        self._sync_alerts_safely()

        email_error = None
        if payload.send_email_receipt and sale.customer_email:
            email_status, email_error = send_receipt_email(
                to_email=sale.customer_email,
                subject=f"{settings.shop_name} Receipt {sale.invoice_number}",
                text_body=render_receipt_text(sale),
                html_body=render_receipt_html(sale),
            )
            sale.email_status = email_status
            if email_status == "SENT":
                sale.email_sent_at = datetime.now()
            self.db.commit()
            self.db.refresh(sale)

        return render_sale(sale, email_error=email_error)

    def email_receipt(self, sale_id: int, payload: SaleEmailRequest) -> dict:
        sale = self._sale(sale_id)
        recipient = payload.email or sale.customer_email
        if not recipient:
            raise ValidationError("Provide an email address to send the receipt.")
        email_status, email_error = send_receipt_email(
            to_email=recipient,
            subject=f"{settings.shop_name} Receipt {sale.invoice_number}",
            text_body=render_receipt_text(sale),
            html_body=render_receipt_html(sale),
        )
        sale.customer_email = recipient
        sale.email_status = email_status
        if email_status == "SENT":
            sale.email_sent_at = datetime.now()
        self.db.commit()
        self.db.refresh(sale)
        return render_sale(sale, email_error=email_error)

    def void(self, sale_id: int, payload: SaleVoidRequest, user: User) -> dict:
        # Lock the sale row so two people cannot void (and restock) the same bill twice.
        self.db.execute(select(Sale.id).where(Sale.id == sale_id).with_for_update()).all()
        sale = self._sale(sale_id)
        if sale.status == "VOIDED":
            raise ConflictError(f"{sale.invoice_number} is already voided.")

        # A branch that was deactivated after the sale must not make the sale un-voidable.
        location = Location.find(self.db, sale.location_id)
        if location is None:
            raise NotFoundError(f"Location #{sale.location_id} was not found.")

        # Returned units are already back on the shelf; voiding as well would count them twice.
        if SaleReturn.returned_quantities(self.db, sale.id):
            raise ConflictError(
                f"{sale.invoice_number} already has customer returns, so it can no longer be voided."
            )

        lock_products(self.db, [item.product_id for item in sale.items])
        for item in sale.items:
            product = Product.find(self.db, item.product_id)
            if product is not None:
                LocationStock.apply_delta(self.db, product, location, item.quantity)

        sale.status = "VOIDED"
        sale.void_reason = payload.reason
        sale.voided_by = user.full_name[:120]
        sale.voided_at = datetime.now()
        self.db.commit()
        self.db.refresh(sale)
        self._sync_alerts_safely()
        return render_sale(sale)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _with_returns(self, rows: list[dict]) -> list[dict]:
        """Add returned_amount / returned_units / return_status to rendered sales (one query)."""
        totals = SaleReturn.totals_by_sale(self.db, [r["id"] for r in rows])
        for row in rows:
            amount, units = totals.get(row["id"], (Decimal("0.00"), 0))
            row["returned_amount"] = float(_q2(amount))
            row["returned_units"] = units
            row["return_status"] = (
                "NONE" if units == 0 else "FULL" if units >= row["total_items"] else "PARTIAL"
            )
        return rows

    def _sale(self, sale_id: int) -> Sale:
        sale = Sale.find(self.db, sale_id)
        if sale is None:
            raise NotFoundError(f"Sale #{sale_id} was not found.")
        return sale

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found.")
        return location

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
