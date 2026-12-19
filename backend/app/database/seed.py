"""Seed the MySQL database with demo data for Sprint 1.

Usage (from the backend folder):
    .venv\\Scripts\\python.exe -m app.database.seed
"""

import re
from datetime import date, timedelta

from sqlalchemy import create_engine, select, text

import app.models  # noqa: F401
from app.core.config import settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.catalog import Brand, Category, Unit
from app.models.fleet import Driver, Vehicle
from app.models.alert import StockBatch, StockThreshold
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.restock import RestockItem, RestockOrder
from app.models.stock import StockCount


def ensure_database() -> None:
    """Create the `stockwise` database when it does not exist yet, and say clearly
    why when MySQL cannot be reached (wrong port, not started, wrong password)."""
    name = settings.db_name.strip()
    if not re.fullmatch(r"\w+", name):
        raise SystemExit(f"DB_NAME '{name}' in backend/.env is not a valid database name.")
    server = create_engine(settings.database_url.set(database=None), isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            connection.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    except Exception as exc:
        raise SystemExit(
            f"\nCannot connect to MySQL at {settings.db_host}:{settings.db_port} "
            f"as user '{settings.db_user}'.\n"
            "Check that MySQL is started in XAMPP, and that DB_PORT, DB_USER and "
            "DB_PASSWORD in backend\\.env match XAMPP.\n"
            f"Details: {exc}"
        ) from exc
    finally:
        server.dispose()


def seed_alert_demo(db) -> None:
    """Sample batches and one location threshold for the alerts demo.

    Runs once, and only while there are no batches or thresholds yet, so it also
    adds the demo to a database that was seeded before this feature existed.
    """
    if db.scalar(select(StockBatch.id).limit(1)) is not None:
        return
    if db.scalar(select(StockThreshold.id).limit(1)) is not None:
        return
    today = date.today()
    locations = Location.ensure_defaults(db)
    warehouse = next((loc for loc in locations if loc.is_primary), None)
    if warehouse is None:
        return
    products = list(db.scalars(select(Product).where(Product.is_active.is_(True))).all())

    for product in products:
        if not product.track_expiry:
            continue
        on_hand = LocationStock.quantity_at(db, product, warehouse)
        if on_hand < 4:
            continue
        old = max(1, on_hand // 3)
        db.add(StockBatch(
            product_id=product.id, location_id=warehouse.id, batch_number=f"{product.sku}-A",
            quantity=old, expiry_date=today + timedelta(days=min(product.expiry_alert_days, 7)),
            received_on=today - timedelta(days=20)))
        db.add(StockBatch(
            product_id=product.id, location_id=warehouse.id, batch_number=f"{product.sku}-B",
            quantity=on_hand - old, expiry_date=today + timedelta(days=120),
            received_on=today - timedelta(days=5)))

    # A warehouse minimum above the product's reorder level, to show a per-location threshold.
    plain = [p for p in products if not p.track_expiry
             and LocationStock.quantity_at(db, p, warehouse) > p.reorder_level]
    if plain:
        product = min(plain, key=lambda p: LocationStock.quantity_at(db, p, warehouse))
        quantity = LocationStock.quantity_at(db, product, warehouse)
        db.add(StockThreshold(location_id=warehouse.id, product_id=product.id, min_quantity=quantity + 5))
    db.commit()
    print("  alert demo: sample batches and one location threshold added")


def seed() -> None:
    ensure_database()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(Product.id).limit(1)) is not None:
            print("Database already contains data - seed skipped.")
            seed_alert_demo(db)
            return

        units = {
            "pc": Unit(name="Piece", symbol="pc"),
            "kg": Unit(name="Kilogram", symbol="kg"),
            "l": Unit(name="Litre", symbol="l"),
            "pack": Unit(name="Pack", symbol="pack"),
        }
        db.add_all(units.values())

        categories = {
            "Beverages": Category(name="Beverages", description="Drinks and juice"),
            "Dairy": Category(name="Dairy", description="Milk, butter, cheese"),
            "Snacks": Category(name="Snacks", description="Chips, biscuits, nuts"),
            "Household": Category(name="Household", description="Cleaning supplies"),
        }
        db.add_all(categories.values())

        brands = {
            "FreshCo": Brand(name="FreshCo", description="Local dairy brand"),
            "Pran": Brand(name="Pran", description="Food and beverage brand"),
            "Nestle": Brand(name="Nestle", description="Global FMCG brand"),
            "CleanPro": Brand(name="CleanPro", description="Household care brand"),
        }
        db.add_all(brands.values())
        db.flush()

        today = date.today()
        products = [
            Product(
                sku="BEV-001",
                name="Mango Juice 1L",
                description="Sweet mango juice bottle",
                category_id=categories["Beverages"].id,
                brand_id=brands["Pran"].id,
                unit_id=units["pc"].id,
                cost_price=95,
                selling_price=120,
                stock_quantity=48,
                reorder_level=15,
            ),
            Product(
                sku="BEV-002",
                name="Mineral Water 2L",
                category_id=categories["Beverages"].id,
                brand_id=brands["FreshCo"].id,
                unit_id=units["pc"].id,
                cost_price=22,
                selling_price=30,
                stock_quantity=12,
                reorder_level=20,
            ),
            Product(
                sku="DRY-001",
                name="Full Cream Milk 1L",
                category_id=categories["Dairy"].id,
                brand_id=brands["FreshCo"].id,
                unit_id=units["l"].id,
                cost_price=78,
                selling_price=95,
                stock_quantity=30,
                reorder_level=10,
                expiry_date=today + timedelta(days=9),
            ),
            Product(
                sku="DRY-002",
                name="Salted Butter 200g",
                category_id=categories["Dairy"].id,
                brand_id=brands["FreshCo"].id,
                unit_id=units["pack"].id,
                cost_price=170,
                selling_price=210,
                stock_quantity=6,
                reorder_level=8,
                expiry_date=today + timedelta(days=25),
            ),
            Product(
                sku="SNK-001",
                name="Potato Crackers 100g",
                category_id=categories["Snacks"].id,
                brand_id=brands["Pran"].id,
                unit_id=units["pack"].id,
                cost_price=25,
                selling_price=35,
                stock_quantity=90,
                reorder_level=25,
            ),
            Product(
                sku="SNK-002",
                name="Chocolate Wafer 50g",
                category_id=categories["Snacks"].id,
                brand_id=brands["Nestle"].id,
                unit_id=units["pc"].id,
                cost_price=32,
                selling_price=45,
                stock_quantity=0,
                reorder_level=20,
            ),
            Product(
                sku="HHD-001",
                name="Dish Wash Liquid 500ml",
                category_id=categories["Household"].id,
                brand_id=brands["CleanPro"].id,
                unit_id=units["pc"].id,
                cost_price=110,
                selling_price=140,
                stock_quantity=22,
                reorder_level=10,
            ),
            Product(
                sku="HHD-002",
                name="Floor Cleaner 1L",
                category_id=categories["Household"].id,
                brand_id=brands["CleanPro"].id,
                unit_id=units["l"].id,
                cost_price=150,
                selling_price=185,
                stock_quantity=3,
                reorder_level=6,
            ),
        ]
        db.add_all(products)
        db.flush()

        drivers = [
            Driver(
                full_name="Rakib Ahmed",
                phone="01711000001",
                license_number="DK-2245678",
                license_expiry=today + timedelta(days=400),
                status="ACTIVE",
            ),
            Driver(
                full_name="Sumon Mia",
                phone="01811000002",
                license_number="DK-3356789",
                license_expiry=today + timedelta(days=200),
                status="ACTIVE",
            ),
            Driver(
                full_name="Jamil Hossain",
                phone="01911000003",
                license_number="DK-4467890",
                license_expiry=today + timedelta(days=90),
                status="ON_LEAVE",
            ),
        ]
        db.add_all(drivers)
        db.flush()

        vehicles = [
            Vehicle(
                plate_number="DHA-GA-11-2345",
                model="Toyota Hiace",
                capacity_kg=1200,
                status="AVAILABLE",
                driver_id=drivers[0].id,
            ),
            Vehicle(
                plate_number="DHA-KHA-22-6789",
                model="Tata Ace",
                capacity_kg=750,
                status="IN_TRANSIT",
                driver_id=drivers[1].id,
            ),
            Vehicle(
                plate_number="CHT-GA-33-1122",
                model="Isuzu Pickup",
                capacity_kg=1500,
                status="MAINTENANCE",
                driver_id=None,
            ),
        ]
        db.add_all(vehicles)

        pending_order = RestockOrder(
            order_number=f"RT-{today.year}-0001",
            shop_name="StockWise Dhanmondi Branch",
            requested_by="Md Moniruzzaman",
            status="PENDING",
            notes="Weekly beverage refill for the front shelf.",
            items=[
                RestockItem(product_id=products[1].id, quantity=60),
                RestockItem(product_id=products[5].id, quantity=40),
            ],
        )
        approved_order = RestockOrder(
            order_number=f"RT-{today.year}-0002",
            shop_name="StockWise Uttara Branch",
            requested_by="Tadline Kabir",
            status="APPROVED",
            notes="Dairy restock before the weekend rush.",
            items=[RestockItem(product_id=products[3].id, quantity=24)],
        )
        db.add_all([pending_order, approved_order])
        db.flush()

        # Stock locations and sample counts (Stock Count & Adjustment).
        locations = Location.ensure_defaults(db, commit=False)
        warehouse = next(loc for loc in locations if loc.is_primary)
        db.add_all(
            [
                StockCount(
                    count_number=f"SC-{today.year}-0001",
                    product_id=products[4].id,
                    location_id=warehouse.id,
                    system_quantity=92,
                    counted_quantity=90,
                    difference=-2,
                    reason="Two packs damaged during handling",
                    counted_by="Md. Wasifur Rahman",
                    status="APPROVED",
                    reviewed_by="Owner",
                    review_note="Damage confirmed",
                ),
                StockCount(
                    count_number=f"SC-{today.year}-0002",
                    product_id=products[3].id,
                    location_id=warehouse.id,
                    system_quantity=6,
                    counted_quantity=4,
                    difference=-2,
                    reason="Shelf check before the weekend",
                    counted_by="Md. Wasifur Rahman",
                    status="PENDING",
                ),
            ]
        )

        db.commit()
        seed_alert_demo(db)
        print("Seed complete.")
        print(f"  units={len(units)} categories={len(categories)} brands={len(brands)}")
        print(f"  products={len(products)} drivers={len(drivers)} vehicles={len(vehicles)}")
        print("  restock orders=2 stock counts=2 locations=3")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
