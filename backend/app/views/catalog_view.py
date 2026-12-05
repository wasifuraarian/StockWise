"""Category, Brand and Unit view.

MVC role: View. Renders the catalog data the controller passes in.
"""

from app.models.catalog import Brand, Category, Unit
from app.schemas.catalog import BrandOut, CategoryOut, UnitOut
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

