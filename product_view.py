"""Product view.

MVC role: View. Renders the product data the controller passes in.
"""

from app.models.product import Product
from app.schemas.product import ProductOut
from app.views import bind


def render_product(product: Product) -> dict:
    return bind(ProductOut, product)


def render_products(products: list[Product]) -> list[dict]:
    return [render_product(product) for product in products]
