"""Supplier return views - Mehedi Hasan Somoy. MVC role: View (API side)."""

from app.models.supplier_return import SupplierReturn
from app.schemas.supplier_return import (
    BatchOption,
    LocationBrief,
    ReturnLookups,
    ReturnOut,
    ReturnProductOption,
    SupplierBrief,
)
from app.views import bind


def render_return(item: SupplierReturn) -> dict:
    return bind(ReturnOut, item)


def render_returns(items: list[SupplierReturn]) -> list[dict]:
    return [render_return(item) for item in items]


def render_lookups(suppliers: list, locations: list) -> dict:
    return ReturnLookups(
        suppliers=[SupplierBrief(id=s.id, name=s.name) for s in suppliers],
        locations=[LocationBrief(id=l.id, name=l.name, kind=l.kind) for l in locations],
    ).model_dump(mode="json")


def render_product_option(product, price, available: int, batches: list, today) -> dict:
    return ReturnProductOption(
        product_id=product.id,
        product_name=product.name,
        sku=product.sku,
        unit_price=price,
        available=available,
        batches=[
            BatchOption(
                id=b.id,
                batch_number=b.batch_number,
                quantity=b.quantity,
                expiry_date=b.expiry_date,
                expired=b.expiry_date < today,
            )
            for b in batches
        ],
    ).model_dump(mode="json")
