"""Sales History & Customer Returns controller (Feature 4).

MVC role: Controller. Validates a return against the original sale, works out the
refund (including the share of the bill discount and VAT the customer paid),
puts the units back into the stock of the branch that sold them, and numbers the
return RET-YYYY-NNNN. Sale search and receipt reprinting reuse SaleController.
"""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.product_helpers import lock_products
from app.models.alert import Alert
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.sale import Sale
from app.models.sale_return import SaleReturn, SaleReturnItem
from app.models.user import User
from app.schemas.sale_return import ReturnCreate
from app.views.sale_return_view import render_return, render_return_html, render_returns

TWO_DP = Decimal("0.01")


def _q2(value: Decimal | float | int | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _bill_ratio(sale: Sale) -> Decimal:
    """What the customer really paid per taka of item value (bill discount and VAT included)."""
    subtotal = Decimal(str(sale.subtotal))
    if subtotal <= 0:
        return Decimal("1")
    return Decimal(str(sale.total_amount)) / subtotal


def _cumulative_refund(line_total: Decimal, ratio: Decimal, sold: int, units: int) -> Decimal:
    """Money owed back for the first `units` units of a line.

    Working with running totals (instead of a rounded unit price) means a line
    returned in several steps always refunds exactly what was paid for it.
    """
    return _q2(line_total * ratio * units / sold)


class SaleReturnController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    def index(
        self,
        *,
        sale_id: int | None = None,
        location_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        return render_returns(
            SaleReturn.listing(
                self.db,
                sale_id=sale_id,
                location_id=location_id,
                date_from=date_from,
                date_to=date_to,
                search=search,
                limit=limit,
            )
        )

    def show(self, return_id: int) -> dict:
        return render_return(self._return(return_id))

    def receipt_html(self, return_id: int) -> str:
        return render_return_html(self._return(return_id))

    def returnable(self, sale_id: int) -> dict:
        """GET /api/returns/sale/{id} - every line of a sale with what can still come back."""
        sale = self._sale(sale_id)
        returned = SaleReturn.returned_quantities(self.db, sale.id)
        refunded = SaleReturn.refunded_amounts(self.db, sale.id)
        ratio = _bill_ratio(sale)
        lines = []
        for item in sale.items:
            done = returned.get(item.id, 0)
            left = item.quantity - done
            owed_now = (
                _cumulative_refund(Decimal(str(item.line_total)), ratio, item.quantity, item.quantity)
                - refunded.get(item.id, Decimal("0"))
                if left
                else Decimal("0")
            )
            lines.append(
                {
                    "sale_item_id": item.id,
                    "product_id": item.product_id,
                    "product_name": item.product_name,
                    "sku": item.sku,
                    "unit_symbol": item.unit_symbol,
                    "sold": item.quantity,
                    "returned": done,
                    "returnable": left,
                    # Indicative price per unit for the preview; the server recalculates on save.
                    "unit_refund": float(_q2(owed_now / left)) if left else 0.0,
                }
            )
        return {
            "sale_id": sale.id,
            "invoice_number": sale.invoice_number,
            "status": sale.status,
            "location_name": sale.location_name,
            "customer_name": sale.customer_name,
            "can_return": sale.status == "COMPLETED" and any(l["returnable"] > 0 for l in lines),
            "lines": lines,
        }

    # ------------------------------------------------------------------ #
    # Process a return
    # ------------------------------------------------------------------ #
    def store(self, payload: ReturnCreate, user: User) -> dict:
        """POST /api/returns. Retried with a fresh number if two returns collide on it."""
        for attempt in range(3):
            try:
                return self._store_once(payload, user)
            except IntegrityError:
                self.db.rollback()
                if attempt == 2:
                    raise ConflictError(
                        "Could not allocate a unique return number. Please try again."
                    )
        raise ConflictError("The return failed. Please try again.")  # pragma: no cover

    def _store_once(self, payload: ReturnCreate, user: User) -> dict:
        # Lock the sale so two people cannot return the same units at the same moment.
        self.db.execute(select(Sale.id).where(Sale.id == payload.sale_id).with_for_update()).all()
        sale = self._sale(payload.sale_id)
        if sale.status != "COMPLETED":
            raise ConflictError(f"{sale.invoice_number} is voided, so nothing can be returned.")

        location = Location.find(self.db, sale.location_id)
        if location is None:
            raise NotFoundError(f"Location #{sale.location_id} was not found.")

        items_by_id = {item.id: item for item in sale.items}
        returned = SaleReturn.returned_quantities(self.db, sale.id)
        refunded = SaleReturn.refunded_amounts(self.db, sale.id)
        ratio = _bill_ratio(sale)

        lock_products(self.db, [items_by_id[e.sale_item_id].product_id for e in payload.items if e.sale_item_id in items_by_id])

        lines: list[SaleReturnItem] = []
        stock_updates: list[tuple[Product, int]] = []
        total_refund = Decimal("0.00")
        for entry in payload.items:
            item = items_by_id.get(entry.sale_item_id)
            if item is None:
                raise ValidationError(
                    f"Line #{entry.sale_item_id} does not belong to {sale.invoice_number}."
                )
            done = returned.get(item.id, 0)
            left = item.quantity - done
            if entry.quantity > left:
                raise ConflictError(
                    f"Only {left} unit(s) of '{item.product_name}' can still be returned "
                    f"(sold {item.quantity}, already returned {done})."
                )
            line_total = Decimal(str(item.line_total))
            after = _cumulative_refund(line_total, ratio, item.quantity, done + entry.quantity)
            before = refunded.get(item.id, Decimal("0.00"))
            line_refund = _q2(max(Decimal("0.00"), after - before))
            total_refund += line_refund
            lines.append(
                SaleReturnItem(
                    sale_item_id=item.id,
                    product_id=item.product_id,
                    product_name=item.product_name,
                    sku=item.sku,
                    unit_symbol=item.unit_symbol,
                    quantity=entry.quantity,
                    line_refund=line_refund,
                )
            )
            product = Product.find(self.db, item.product_id)
            if product is not None:
                stock_updates.append((product, entry.quantity))

        # Returned goods go back onto the shelf of the branch that sold them.
        for product, qty in stock_updates:
            LocationStock.apply_delta(self.db, product, location, qty)

        sale_return = SaleReturn(
            return_number=SaleReturn.next_number(self.db, SaleReturn.return_number, "RET"),
            sale_id=sale.id,
            location_id=location.id,
            processed_by_user_id=user.id,
            processed_by_name=user.full_name[:120],
            refund_method=payload.refund_method,
            refund_amount=_q2(total_refund),
            reason=payload.reason,
            notes=payload.notes,
            items=lines,
        )
        self.db.add(sale_return)
        self.db.commit()
        self.db.refresh(sale_return)
        self._sync_alerts_safely()
        return render_return(sale_return)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _sale(self, sale_id: int) -> Sale:
        sale = Sale.find(self.db, sale_id)
        if sale is None:
            raise NotFoundError(f"Sale #{sale_id} was not found.")
        return sale

    def _return(self, return_id: int) -> SaleReturn:
        found = SaleReturn.find(self.db, return_id)
        if found is None:
            raise NotFoundError(f"Return #{return_id} was not found.")
        return found

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
