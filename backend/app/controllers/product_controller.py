"""Product catalogue controller.

MVC role: Controller. Owned by Md. Wasifur Rahman - "Product Catalogue".

Every /api/products request enters here: the controller validates the input,
applies the business rules, asks the Product model for data and hands the
result to the product view.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.catalog import Brand, Category, Unit
from app.models.product import Product
from app.models.stock import StockCount
from app.models.transfer import StockTransfer
from app.schemas.product import ProductCreate, ProductUpdate
from app.views.product_view import render_product, render_products

EXPIRY_FILTERS = ("tracked", "expiring", "expired")


class ProductController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #
    def index(
        self,
        *,
        search: str | None = None,
        category_id: int | None = None,
        brand_id: int | None = None,
        unit_id: int | None = None,
        low_stock: bool = False,
        expiry: str | None = None,
        include_inactive: bool = False,
        removed: bool = False,
    ) -> list[dict]:
        """GET /api/products - the catalogue, searched and filtered."""
        if expiry is not None and expiry not in EXPIRY_FILTERS:
            raise ValidationError(f"expiry must be one of: {', '.join(EXPIRY_FILTERS)}")
        products = Product.all(
            self.db,
            search=search,
            category_id=category_id,
            brand_id=brand_id,
            unit_id=unit_id,
            low_stock=low_stock,
            expiry=expiry,
            include_inactive=include_inactive,
            only_inactive=removed,
        )
        return render_products(products)

    def show(self, product_id: int) -> dict:
        """GET /api/products/{id} - one product."""
        return render_product(self._product(product_id))

    def expiry_overview(self) -> dict:
        """GET /api/products/expiry-summary - how many tracked products are expiring or expired."""
        return Product.expiry_counts(self.db)

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #
    def store(self, payload: ProductCreate) -> dict:
        """POST /api/products - add a product."""
        data = payload.model_dump()
        if "track_expiry" not in payload.model_fields_set:
            # Older clients only send a date: a date means "track it".
            data["track_expiry"] = data["expiry_date"] is not None
        if Product.sku_exists(self.db, data["sku"]):
            raise ConflictError(f"SKU '{data['sku']}' already exists")
        self._check_references(data)
        self._apply_expiry_rules(data)
        return render_product(Product(**data).save(self.db))

    def update(self, product_id: int, payload: ProductUpdate) -> dict:
        """PATCH /api/products/{id} - change the editable columns."""
        product = self._product(product_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("sku") and Product.sku_exists(
            self.db, data["sku"], exclude_id=product.id
        ):
            raise ConflictError(f"SKU '{data['sku']}' already exists")
        self._check_references(data)
        self._apply_expiry_rules(data, existing=product)
        if data.get("is_active") is False and product.is_active:
            self._ensure_removable(product)
        return render_product(product.update(self.db, data))

    def destroy(self, product_id: int) -> dict:
        """DELETE /api/products/{id} - soft delete, the row stays for reporting."""
        product = self._product(product_id)
        self._ensure_removable(product)
        return render_product(product.update(self.db, {"is_active": False}))

    # ------------------------------------------------------------------ #
    # Business rules / request helpers
    # ------------------------------------------------------------------ #
    def _ensure_removable(self, product: Product) -> None:
        on_road = StockTransfer.incoming_units(self.db)
        if any(product_id == product.id for product_id, _ in on_road):
            raise ConflictError(f"'{product.name}' is in a transfer that has not arrived yet")
        if product.stock_quantity > 0:
            raise ConflictError(
                f"'{product.name}' still has {product.stock_quantity} unit(s) in stock; "
                "sell, return or count it down to zero first"
            )
        if StockCount.pending_for_product(self.db, product.id):
            raise ConflictError(
                f"'{product.name}' has a stock count waiting for owner approval; "
                "resolve it before removing the product"
            )

    def _product(self, product_id: int) -> Product:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError(f"Product #{product_id} was not found")
        return product

    def _check_references(self, data: dict) -> None:
        """A product may only point at an existing category, brand or unit."""
        references = (
            ("category_id", Category, "Category"),
            ("brand_id", Brand, "Brand"),
            ("unit_id", Unit, "Unit"),
        )
        for field, model, label in references:
            value = data.get(field)
            if value is not None and model.find(self.db, value) is None:
                raise NotFoundError(f"{label} #{value} was not found")

    @staticmethod
    def _apply_expiry_rules(data: dict, existing: Product | None = None) -> None:
        """Expiry tracking on needs an expiry date; tracking off clears it."""
        tracked = data.get("track_expiry", existing.track_expiry if existing else False)
        expiry_date = (
            data["expiry_date"]
            if "expiry_date" in data
            else (existing.expiry_date if existing else None)
        )
        if tracked and expiry_date is None:
            raise ValidationError("Enter an expiry date for a product with expiry tracking")
        if not tracked:
            data["expiry_date"] = None
