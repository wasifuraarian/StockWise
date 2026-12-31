"""Product catalogue routes.

MVC role: Router. Owned by Md. Wasifur Rahman - "Product Catalogue".
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.controllers.product_controller import ProductController
from app.core.permissions import CATALOGUE_EDITORS, STAFF_ROLES, require_roles
from app.database.session import get_db
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate

router = APIRouter(
    prefix="/products",
    tags=["Wasifur Rahman | Product Catalogue"],
    # Suppliers and drivers are outside people: no access to stock or cost prices.
    dependencies=[Depends(require_roles(*STAFF_ROLES, action="view products"))],
)

# Everyone signed in can browse; only authorised staff change the catalogue.
can_edit = require_roles(*CATALOGUE_EDITORS, action="add, edit or remove products")


@router.get("", response_model=list[ProductOut])
def list_products(
    search: str | None = Query(default=None, max_length=120),
    category_id: int | None = None,
    brand_id: int | None = None,
    unit_id: int | None = None,
    low_stock: bool = False,
    expiry: str | None = Query(default=None, max_length=20),
    include_inactive: bool = False,
    removed: bool = False,
    db: Session = Depends(get_db),
):
    return ProductController(db).index(
        search=search,
        category_id=category_id,
        brand_id=brand_id,
        unit_id=unit_id,
        low_stock=low_stock,
        expiry=expiry,
        include_inactive=include_inactive,
        removed=removed,
    )


@router.get("/expiry-summary")
def expiry_summary(db: Session = Depends(get_db)):
    """Counts of expiry-tracked products that are expiring soon or already expired."""
    return ProductController(db).expiry_overview()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return ProductController(db).show(product_id)


@router.post(
    "",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(can_edit)],
)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    return ProductController(db).store(payload)


@router.patch("/{product_id}", response_model=ProductOut, dependencies=[Depends(can_edit)])
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
):
    return ProductController(db).update(product_id, payload)


@router.delete("/{product_id}", response_model=ProductOut, dependencies=[Depends(can_edit)])
def deactivate_product(product_id: int, db: Session = Depends(get_db)):
    """Soft delete: the product stays for reporting but leaves the catalogue."""
    return ProductController(db).destroy(product_id)
