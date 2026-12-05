"""Brand controller.

MVC role: Controller. Owned by Tadline Kabir - "Category, Brand & Unit Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Brand
from app.models.product import Product
from app.schemas.catalog import BrandCreate, BrandUpdate
from app.views.catalog_view import render_brand, render_brands


class BrandController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self) -> list[dict]:
        """GET /api/catalog/brands."""
        return render_brands(Brand.all(self.db))

    def store(self, payload: BrandCreate) -> dict:
        """POST /api/catalog/brands."""
        data = payload.model_dump()
        self._ensure_unique(data["name"])
        return render_brand(Brand(**data).save(self.db))

    def update(self, brand_id: int, payload: BrandUpdate) -> dict:
        """PATCH /api/catalog/brands/{id}."""
        brand = self._brand(brand_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("name"):
            self._ensure_unique(data["name"], exclude_id=brand.id)
        return render_brand(brand.update(self.db, data))

    def destroy(self, brand_id: int) -> None:
        """DELETE /api/catalog/brands/{id}."""
        brand = self._brand(brand_id)
        used_by = Product.count_where(self.db, Product.brand_id == brand.id)
        if used_by:
            raise ConflictError(
                f"Brand is used by {used_by} product(s). Reassign them first."
            )
        brand.delete(self.db)

    def _brand(self, brand_id: int) -> Brand:
        brand = Brand.find(self.db, brand_id)
        if brand is None:
            raise NotFoundError(f"Brand #{brand_id} was not found")
        return brand

    def _ensure_unique(self, name: str, exclude_id: int | None = None) -> None:
        if Brand.name_exists(self.db, name, exclude_id=exclude_id):
            raise ConflictError(f"Brand '{name}' already exists")

