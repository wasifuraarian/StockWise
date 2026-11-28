"""Product catalogue controller.

MVC role: Controller. Owned by Md. Wasifur Rahman - "Product Catalogue".

Every /api/products request enters here: the controller validates the input,
applies the business rules, asks the Product model for data and hands the
result to the product view.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Brand, Category, Unit
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductUpdate
from app.views.product_view import render_product, render_products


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
        low_stock: bool = False,
        include_inactive: bool = False,
    ) -> list[dict]:
        """GET /api/products - the catalogue, filtered."""
        products = Product.all(
            self.db,
            search=search,
            category_id=category_id,
            brand_id=brand_id,
            low_stock=low_stock,
            include_inactive=include_inactive,
        )
        return render_products(products)

    def show(self, product_id: int) -> dict:
        """GET /api/products/{id} - one product."""
        return render_product(self._product(product_id))

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #
    def store(self, payload: ProductCreate) -> dict:
        """POST /api/products - add a product."""
        data = payload.model_dump()
        if Product.sku_exists(self.db, data["sku"]):
            raise ConflictError(f"SKU '{data['sku']}' already exists")
        self._check_references(data)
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
        return render_product(product.update(self.db, data))

    def destroy(self, product_id: int) -> dict:
        """DELETE /api/products/{id} - soft delete, the row stays for reporting."""
        product = self._product(product_id)
        return render_product(product.update(self.db, {"is_active": False}))

    # ------------------------------------------------------------------ #
    # Business rules / request helpers
    # ------------------------------------------------------------------ #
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
