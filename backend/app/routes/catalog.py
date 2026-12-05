"""Category, Brand & Unit routes.

MVC role: Router. Owned by Tadline Kabir - "Category, Brand & Unit Management".
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers.brand_controller import BrandController
from app.controllers.category_controller import CategoryController
from app.controllers.unit_controller import UnitController
from app.database.session import get_db
from app.schemas.catalog import (
    BrandCreate,
    BrandOut,
    BrandUpdate,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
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
