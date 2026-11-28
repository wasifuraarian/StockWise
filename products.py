"""Product catalogue routes.

MVC role: Router. Owned by Md. Wasifur Rahman - "Product Catalogue".
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.product_controller import ProductController
from app.database.session import get_db
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate

router = APIRouter(prefix="/products", tags=["Wasifur Rahman | Product Catalogue"])


@router.get("", response_model=list[ProductOut])
def list_products(
    search: str | None = Query(default=None, max_length=120),
    category_id: int | None = None,
    brand_id: int | None = None,
    low_stock: bool = False,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    return ProductController(db).index(
        search=search,
        category_id=category_id,
        brand_id=brand_id,
        low_stock=low_stock,
        include_inactive=include_inactive,
    )


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return ProductController(db).show(product_id)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    return ProductController(db).store(payload)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
):
    return ProductController(db).update(product_id, payload)


@router.delete("/{product_id}", response_model=ProductOut)
def deactivate_product(product_id: int, db: Session = Depends(get_db)):
    """Soft delete: the product stays for reporting but leaves the catalogue."""
    return ProductController(db).destroy(product_id)
