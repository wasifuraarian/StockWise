"""Category, Brand, Unit and Supplier view.

MVC role: View. Renders the catalog data the controller passes in.
"""

from app.models.catalog import Brand, Category, Supplier, Unit
from app.schemas.catalog import (
    BrandOut,
    CategoryOut,
    SupplierOut,
    SupplierProductOut,
    UnitOut,
)
from app.views import bind


def render_category(category: Category) -> dict:
    return bind(CategoryOut, category)


def render_categories(categories: list[Category]) -> list[dict]:
    return [render_category(category) for category in categories]


def render_brand(brand: Brand) -> dict:
    return bind(BrandOut, brand)


def render_brands(brands: list[Brand]) -> list[dict]:
    return [render_brand(brand) for brand in brands]


def render_unit(unit: Unit) -> dict:
    return bind(UnitOut, unit)


def render_units(units: list[Unit]) -> list[dict]:
    return [render_unit(unit) for unit in units]


# --------------------------------------------------------------------------- #
# Suppliers (Feature 14)
# --------------------------------------------------------------------------- #
def render_supplier(supplier: Supplier, product_count: int = 0) -> dict:
    data = bind(SupplierOut, supplier)
    data["product_count"] = product_count
    return data


def render_suppliers(suppliers: list[Supplier], counts: dict[int, int]) -> list[dict]:
    return [render_supplier(s, counts.get(s.id, 0)) for s in suppliers]


def render_supplier_product(link, product) -> dict:
    return SupplierProductOut(
        id=link.id,
        product_id=product.id,
        product_name=product.name,
        product_code=getattr(product, "sku", None),
        supplier_price=(
            float(link.supplier_price) if link.supplier_price is not None else None
        ),
        lead_time_days=link.lead_time_days,
    ).model_dump(mode="json")


def render_supplier_detail(supplier: Supplier, rows: list[tuple]) -> dict:
    data = render_supplier(supplier, len(rows))
    data["products"] = [
        render_supplier_product(link, product) for link, product in rows
    ]
    return data
