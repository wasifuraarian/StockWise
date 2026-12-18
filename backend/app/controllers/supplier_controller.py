"""Supplier controller.

MVC role: Controller. Owned by Tadline Kabir - Feature 14 "Supplier Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Supplier, SupplierProduct
from app.models.product import Product
from app.schemas.catalog import (
    SupplierCreate,
    SupplierDeliveryIn,
    SupplierProductIn,
    SupplierUpdate,
)
from app.views.catalog_view import (
    render_supplier,
    render_supplier_detail,
    render_suppliers,
)


class SupplierController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, search: str | None = None, active: bool | None = None) -> list[dict]:
        """GET /api/catalog/suppliers."""
        suppliers = Supplier.search(self.db, search, active)
        return render_suppliers(suppliers, SupplierProduct.counts_by_supplier(self.db))

    def show(self, supplier_id: int) -> dict:
        """GET /api/catalog/suppliers/{id} - profile, products and rating."""
        supplier = self._supplier(supplier_id)
        rows = SupplierProduct.rows_for_supplier(self.db, supplier.id)
        return render_supplier_detail(supplier, rows)

    def store(self, payload: SupplierCreate) -> dict:
        """POST /api/catalog/suppliers."""
        data = payload.model_dump()
        data["name"] = data["name"].strip()
        self._ensure_unique(data["name"], data.get("email"))
        supplier = Supplier(**data).save(self.db)
        supplier = supplier.update(self.db, {"code": f"SUP-{supplier.id:04d}"})
        return render_supplier(supplier)

    def update(self, supplier_id: int, payload: SupplierUpdate) -> dict:
        """PATCH /api/catalog/suppliers/{id}."""
        supplier = self._supplier(supplier_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("name"):
            data["name"] = data["name"].strip()
        self._ensure_unique(
            data.get("name"), data.get("email"), exclude_id=supplier.id
        )
        supplier = supplier.update(self.db, data)
        count = len(SupplierProduct.rows_for_supplier(self.db, supplier.id))
        return render_supplier(supplier, count)

    def destroy(self, supplier_id: int) -> None:
        """DELETE /api/catalog/suppliers/{id}."""
        supplier = self._supplier(supplier_id)
        if supplier.total_deliveries:
            raise ConflictError(
                f"Supplier has {supplier.total_deliveries} recorded delivery(ies). "
                "Mark it inactive instead of deleting."
            )
        SupplierProduct.delete_for_supplier(self.db, supplier.id)
        supplier.delete(self.db)

    def add_product(self, supplier_id: int, payload: SupplierProductIn) -> dict:
        """POST /api/catalog/suppliers/{id}/products."""
        supplier = self._supplier(supplier_id)
        product = Product.find(self.db, payload.product_id)
        if product is None:
            raise NotFoundError(f"Product #{payload.product_id} was not found")
        if SupplierProduct.find_link(self.db, supplier.id, product.id):
            raise ConflictError("This supplier already supplies that product")
        SupplierProduct(supplier_id=supplier.id, **payload.model_dump()).save(self.db)
        return self.show(supplier.id)

    def remove_product(self, supplier_id: int, product_id: int) -> None:
        """DELETE /api/catalog/suppliers/{id}/products/{product_id}."""
        supplier = self._supplier(supplier_id)
        link = SupplierProduct.find_link(self.db, supplier.id, product_id)
        if link is None:
            raise NotFoundError("That product is not linked to this supplier")
        link.delete(self.db)

    def record_delivery(self, supplier_id: int, payload: SupplierDeliveryIn) -> dict:
        """POST /api/catalog/suppliers/{id}/deliveries - updates the rating."""
        supplier = self._supplier(supplier_id).record_delivery(
            self.db, payload.on_time
        )
        count = len(SupplierProduct.rows_for_supplier(self.db, supplier.id))
        return render_supplier(supplier, count)

    def _supplier(self, supplier_id: int) -> Supplier:
        supplier = Supplier.find(self.db, supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier #{supplier_id} was not found")
        return supplier

    def _ensure_unique(
        self, name: str | None, email: str | None, exclude_id: int | None = None
    ) -> None:
        if name and Supplier.name_exists(self.db, name, exclude_id=exclude_id):
            raise ConflictError(f"Supplier '{name}' already exists")
        if email and Supplier.email_exists(self.db, email, exclude_id=exclude_id):
            raise ConflictError(f"A supplier with email '{email}' already exists")
