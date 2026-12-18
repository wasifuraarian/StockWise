"""Category, Brand, Unit & Supplier routes.

MVC role: Router. Owned by Tadline Kabir - "Category, Brand & Unit Management"
and "Supplier Management".
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.brand_controller import BrandController
from app.controllers.category_controller import CategoryController
from app.controllers.supplier_controller import SupplierController
from app.controllers.unit_controller import UnitController
from app.database.session import get_db
from app.schemas.catalog import (
    BrandCreate,
    BrandOut,
    BrandUpdate,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    SupplierCreate,
    SupplierDeliveryIn,
    SupplierDetailOut,
    SupplierOut,
    SupplierProductIn,
    SupplierUpdate,
    UnitCreate,
    UnitOut,
    UnitUpdate,
)

router = APIRouter(
    prefix="/catalog",
    tags=["Tadline Kabir | Category, Brand & Unit Management"],
)


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return CategoryController(db).index()


@router.post(
    "/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED
)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    return CategoryController(db).store(payload)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db)
):
    return CategoryController(db).update(category_id, payload)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    CategoryController(db).destroy(category_id)


# --------------------------------------------------------------------------- #
# Brands
# --------------------------------------------------------------------------- #
@router.get("/brands", response_model=list[BrandOut])
def list_brands(db: Session = Depends(get_db)):
    return BrandController(db).index()


@router.post("/brands", response_model=BrandOut, status_code=status.HTTP_201_CREATED)
def create_brand(payload: BrandCreate, db: Session = Depends(get_db)):
    return BrandController(db).store(payload)


@router.patch("/brands/{brand_id}", response_model=BrandOut)
def update_brand(brand_id: int, payload: BrandUpdate, db: Session = Depends(get_db)):
    return BrandController(db).update(brand_id, payload)


@router.delete("/brands/{brand_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_brand(brand_id: int, db: Session = Depends(get_db)):
    BrandController(db).destroy(brand_id)


# --------------------------------------------------------------------------- #
# Units
# --------------------------------------------------------------------------- #
@router.get("/units", response_model=list[UnitOut])
def list_units(db: Session = Depends(get_db)):
    return UnitController(db).index()


@router.post("/units", response_model=UnitOut, status_code=status.HTTP_201_CREATED)
def create_unit(payload: UnitCreate, db: Session = Depends(get_db)):
    return UnitController(db).store(payload)


@router.patch("/units/{unit_id}", response_model=UnitOut)
def update_unit(unit_id: int, payload: UnitUpdate, db: Session = Depends(get_db)):
    return UnitController(db).update(unit_id, payload)


@router.delete("/units/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_unit(unit_id: int, db: Session = Depends(get_db)):
    UnitController(db).destroy(unit_id)


# --------------------------------------------------------------------------- #
# Suppliers (Feature 14)
# --------------------------------------------------------------------------- #
@router.get("/suppliers", response_model=list[SupplierOut])
def list_suppliers(
    search: str | None = None,
    active: bool | None = None,
    db: Session = Depends(get_db),
):
    return SupplierController(db).index(search, active)


@router.post(
    "/suppliers", response_model=SupplierOut, status_code=status.HTTP_201_CREATED
)
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db)):
    return SupplierController(db).store(payload)


@router.get("/suppliers/{supplier_id}", response_model=SupplierDetailOut)
def show_supplier(supplier_id: int, db: Session = Depends(get_db)):
    return SupplierController(db).show(supplier_id)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int, payload: SupplierUpdate, db: Session = Depends(get_db)
):
    return SupplierController(db).update(supplier_id, payload)


@router.delete("/suppliers/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(supplier_id: int, db: Session = Depends(get_db)):
    SupplierController(db).destroy(supplier_id)


@router.post(
    "/suppliers/{supplier_id}/products",
    response_model=SupplierDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def add_supplier_product(
    supplier_id: int, payload: SupplierProductIn, db: Session = Depends(get_db)
):
    return SupplierController(db).add_product(supplier_id, payload)


@router.delete(
    "/suppliers/{supplier_id}/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_supplier_product(
    supplier_id: int, product_id: int, db: Session = Depends(get_db)
):
    SupplierController(db).remove_product(supplier_id, product_id)


@router.post("/suppliers/{supplier_id}/deliveries", response_model=SupplierOut)
def record_supplier_delivery(
    supplier_id: int, payload: SupplierDeliveryIn, db: Session = Depends(get_db)
):
    return SupplierController(db).record_delivery(supplier_id, payload)
