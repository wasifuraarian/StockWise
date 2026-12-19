"""Product/stock helpers shared by the POS and Forecast controllers.

MVC role: infrastructure. Replaces the copies that used to live in both
sale_controller.py and forecast_controller.py.
"""

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.location import Location, LocationStock
from app.models.product import Product


def query_active_products(db: Session, search: str | None = None) -> list[Product]:
    """Active products, optionally filtered by name, SKU or barcode (when the column exists)."""
    stmt = select(Product).where(Product.is_active.is_(True)).order_by(Product.name.asc())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions = [Product.name.like(pattern), Product.sku.like(pattern)]
        barcode_col = getattr(Product, "barcode", None)
        if barcode_col is not None:
            conditions.append(barcode_col.like(pattern))
        stmt = stmt.where(or_(*conditions))
    return list(db.scalars(stmt).all())


def lock_products(db: Session, product_ids: list[int]) -> None:
    """Row-lock the given products (sorted, to avoid deadlocks) for the rest of the transaction.

    Two cashiers selling, or two people receiving, the same product now queue up
    instead of both reading the same stock figure.
    """
    ids = sorted(set(product_ids))
    if not ids:
        return
    db.execute(
        select(Product.id).where(Product.id.in_(ids)).order_by(Product.id).with_for_update()
    ).all()


def location_qty_map(db: Session, location: Location, products: list[Product]) -> dict[int, int]:
    """Units of each product held at one location."""
    if not products:
        return {}
    if location.is_primary:
        held_rows = db.execute(
            select(LocationStock.product_id, func.coalesce(func.sum(LocationStock.quantity), 0))
            .group_by(LocationStock.product_id)
        ).all()
        held_map = {pid: int(qty or 0) for pid, qty in held_rows}
        return {p.id: max(0, int(p.stock_quantity or 0) - held_map.get(p.id, 0)) for p in products}
    loc_rows = db.execute(
        select(LocationStock.product_id, LocationStock.quantity).where(
            LocationStock.location_id == location.id
        )
    ).all()
    loc_map = {pid: int(qty or 0) for pid, qty in loc_rows}
    return {p.id: loc_map.get(p.id, 0) for p in products}


def unit_symbol(product: Product) -> str | None:
    sym = getattr(product, "unit_symbol", None)
    if sym:
        return sym
    unit = getattr(product, "unit", None)
    return getattr(unit, "symbol", None) if unit else None


def category_name(product: Product) -> str | None:
    name = getattr(product, "category_name", None)
    if name:
        return name
    cat = getattr(product, "category", None)
    return getattr(cat, "name", None) if cat else None


def brand_name(product: Product) -> str | None:
    name = getattr(product, "brand_name", None)
    if name:
        return name
    br = getattr(product, "brand", None)
    return getattr(br, "name", None) if br else None


def expiry_info(product: Product) -> tuple[str | None, int | None]:
    exp_status = getattr(product, "expiry_status", None)
    days_left = getattr(product, "days_to_expiry", None)
    if exp_status is not None or not getattr(product, "track_expiry", False):
        return (exp_status, days_left)
    exp_date = getattr(product, "expiry_date", None)
    if exp_date is None:
        return (None, None)
    delta = (exp_date - date.today()).days
    if delta < 0:
        return ("EXPIRED", delta)
    if delta <= 30:
        return ("EXPIRING", delta)
    return ("OK", delta)
