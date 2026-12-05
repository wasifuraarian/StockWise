"""Category controller.

MVC role: Controller. Owned by Tadline Kabir - "Category, Brand & Unit Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import Category
from app.models.product import Product
from app.schemas.catalog import CategoryCreate, CategoryUpdate
from app.views.catalog_view import render_categories, render_category


class CategoryController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self) -> list[dict]:
        """GET /api/catalog/categories."""
        return render_categories(Category.all(self.db))

    def store(self, payload: CategoryCreate) -> dict:
        """POST /api/catalog/categories."""
        data = payload.model_dump()
        self._ensure_unique(data["name"])
        return render_category(Category(**data).save(self.db))

    def update(self, category_id: int, payload: CategoryUpdate) -> dict:
        """PATCH /api/catalog/categories/{id}."""
        category = self._category(category_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("name"):
            self._ensure_unique(data["name"], exclude_id=category.id)
        return render_category(category.update(self.db, data))

    def destroy(self, category_id: int) -> None:
        """DELETE /api/catalog/categories/{id}."""
        category = self._category(category_id)
        used_by = Product.count_where(self.db, Product.category_id == category.id)
        if used_by:
            raise ConflictError(
                f"Category is used by {used_by} product(s). Reassign them first."
            )
        category.delete(self.db)

    def _category(self, category_id: int) -> Category:
        category = Category.find(self.db, category_id)
        if category is None:
            raise NotFoundError(f"Category #{category_id} was not found")
        return category

    def _ensure_unique(self, name: str, exclude_id: int | None = None) -> None:
        if Category.name_exists(self.db, name, exclude_id=exclude_id):
            raise ConflictError(f"Category '{name}' already exists")

