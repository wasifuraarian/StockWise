"""Supplier return controller - Feature 20, owned by Mehedi Hasan Somoy.

MVC role: Controller. Sends damaged or expired goods back to a supplier: the
units leave the stock of one location and their value becomes a credit that
reduces what the shop still owes that supplier.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.product_helpers import lock_products
from app.models.alert import Alert, StockBatch
from app.models.catalog import Supplier, SupplierProduct
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.supplier_return import EXPIRED, SupplierReturn, SupplierReturnItem
from app.models.user import User
from app.schemas.supplier_return import ReturnCreate
from app.views.supplier_return_view import (
    render_lookups,
    render_product_option,
    render_return,
    render_returns,
)


class SupplierReturnController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def lookups(self) -> dict:
        """GET .../supplier-returns/lookups - suppliers and locations for the form."""
        return render_lookups(Supplier.search(self.db), Location.ensure_defaults(self.db))

    def products(self, supplier_id: int, location_id: int) -> list[dict]:
        """The products this supplier can take back, with stock and batches at one location."""
        supplier = self._supplier(supplier_id)
        location = self._location(location_id)
        products = [p for p in self._supplied_products(supplier.id).values() if p.is_active]
        quantities = {p.id: LocationStock.quantity_at(self.db, p, location) for p in products}
        today = date.today()
        rows = []
        for product in sorted(products, key=lambda p: p.name.lower()):
            batches = [
                b for b in StockBatch.listing(self.db, product_id=product.id, location_id=location.id)
                if b.quantity > 0
            ]
            rows.append(
                render_product_option(
                    product, self._credit_price(supplier.id, product), quantities[product.id], batches, today
                )
            )
        return rows

    def index(self, *, supplier_id: int | None = None, reason: str | None = None) -> list[dict]:
        return render_returns(SupplierReturn.all(self.db, supplier_id=supplier_id, reason=reason))

    def store(self, payload: ReturnCreate, user: User) -> dict:
        supplier = self._supplier(payload.supplier_id)
        location = self._location(payload.location_id)

        keys = [(line.product_id, line.batch_id) for line in payload.items]
        if len(set(keys)) != len(keys):
            raise ValidationError("The same product and batch is listed twice. Combine the quantities.")

        lock_products(self.db, [line.product_id for line in payload.items])
        supplied = self._supplied_products(supplier.id)
        wanted: dict[int, int] = {}
        for line in payload.items:
            product = supplied.get(line.product_id)
            if product is None:
                name = getattr(Product.find(self.db, line.product_id), "name", f"#{line.product_id}")
                raise ConflictError(f"'{name}' is not a product of {supplier.name}")
            wanted[product.id] = wanted.get(product.id, 0) + line.quantity

        for product_id, quantity in wanted.items():
            product = supplied[product_id]
            have = LocationStock.quantity_at(self.db, product, location)
            if quantity > have:
                raise ConflictError(
                    f"Not enough '{product.name}' at {location.name}: {have} in stock, {quantity} to return"
                )

        items, batches = [], []
        for line in payload.items:
            product = supplied[line.product_id]
            batch = self._batch(line, product, location, payload.reason)
            items.append(
                SupplierReturnItem(
                    product_id=product.id,
                    batch_id=batch.id if batch else None,
                    batch_number=batch.batch_number if batch else None,
                    quantity=line.quantity,
                    unit_price=self._credit_price(supplier.id, product),
                )
            )
            batches.append(batch)

        total = sum((item.line_total for item in items), Decimal("0.00"))
        record = SupplierReturn(
            return_number=SupplierReturn.next_number(self.db, SupplierReturn.return_number, "RTS"),
            supplier_id=supplier.id,
            location_id=location.id,
            reason=payload.reason,
            total_amount=total,
            notes=payload.notes,
            created_by=user.full_name[:80],
            items=items,
        )
        # Take the units out of stock, then record the return, in one commit.
        for item, batch in zip(items, batches):
            LocationStock.apply_delta(self.db, supplied[item.product_id], location, -item.quantity)
            if batch is not None:
                batch.quantity -= item.quantity
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        self._sync_alerts_safely()
        return render_return(record)

    # ------------------------------------------------------------------ #
    def _supplier(self, supplier_id: int) -> Supplier:
        supplier = Supplier.find(self.db, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier was not found")
        return supplier

    def _location(self, location_id: int) -> Location:
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError("Location was not found")
        return location

    def _supplied_products(self, supplier_id: int) -> dict[int, Product]:
        """Products linked to the supplier plus products ordered from them."""
        found = {product.id: product for _, product in SupplierProduct.rows_for_supplier(self.db, supplier_id)}
        for product_id in SupplierReturn.purchased_product_ids(self.db, supplier_id) - set(found):
            product = Product.find(self.db, product_id)
            if product is not None:
                found[product_id] = product
        return found

    def _credit_price(self, supplier_id: int, product: Product) -> Decimal:
        """What one unit is worth: the last order price, else the supplier's price, else our cost."""
        price = SupplierReturn.last_order_price(self.db, supplier_id, product.id)
        if price is None:
            link = SupplierProduct.find_link(self.db, supplier_id, product.id)
            if link is not None and link.supplier_price is not None:
                price = Decimal(link.supplier_price)
        if price is None:
            price = Decimal(product.cost_price or 0)
        return price.quantize(Decimal("0.01"))

    def _batch(self, line, product: Product, location: Location, reason: str) -> StockBatch | None:
        if line.batch_id is None:
            return None
        batch = StockBatch.find(self.db, line.batch_id)
        if batch is None:
            raise NotFoundError(f"Batch #{line.batch_id} was not found")
        if batch.product_id != product.id or batch.location_id != location.id:
            raise ValidationError(f"Batch {batch.batch_number} is not '{product.name}' stock at {location.name}")
        if line.quantity > batch.quantity:
            raise ConflictError(f"Batch {batch.batch_number} has only {batch.quantity} unit(s) left")
        if reason == EXPIRED and batch.expiry_date >= date.today():
            raise ValidationError(f"Batch {batch.batch_number} has not expired yet")
        return batch

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
