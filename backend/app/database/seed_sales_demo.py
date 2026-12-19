r"""Seed 90 days of realistic demo POS sales history for Demand Forecasting.

Does NOT modify current products.stock_quantity or location_stocks so your live
inventory counts stay untouched. Safe to run more than once (skips if sales exist).

Usage (from the backend folder):
    .venv\Scripts\python.exe -m app.database.seed_sales_demo
"""

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import random

from sqlalchemy import select

import app.models  # noqa: F401
from app.core.config import settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.location import Location
from app.models.product import Product
from app.models.sale import Sale, SaleItem, SalePayment
from app.models.user import User


DEMO_DAYS = 90


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def seed_sales_demo() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(Sale.id).limit(1)) is not None:
            print("Sales table already contains data - demo sales seed skipped.")
            return

        locations = Location.ensure_defaults(db)
        primary = next((loc for loc in locations if loc.is_primary), locations[0])
        products = list(
            db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.id)).all()
        )
        if not products:
            print("No active products found. Run `python -m app.database.seed` first.")
            return

        cashier = db.scalars(
            select(User).where(User.is_active.is_(True)).order_by(User.id)
        ).first()
        cashier_id = cashier.id if cashier else None
        cashier_name = cashier.full_name if cashier else "Demo Cashier"

        rng = random.Random(42)
        now = datetime.now()
        vat_rate = Decimal(str(settings.vat_default_percent or 0))
        seq = 1
        methods = ("CASH", "CASH", "MOBILE", "CARD")

        # Weighted velocity profile by SKU index so forecast urgencies show variety.
        for days_ago in range(DEMO_DAYS - 1, -1, -1):
            sale_day = now - timedelta(days=days_ago)
            is_weekend = sale_day.weekday() in (4, 5)  # Friday/Saturday in Bangladesh
            tickets_today = rng.randint(2, 4) + (1 if is_weekend else 0)

            for t in range(tickets_today):
                hour = rng.randint(10, 20)
                minute = rng.randint(0, 59)
                created_at = sale_day.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if created_at > now:
                    created_at = now - timedelta(minutes=rng.randint(5, 60))

                chosen = rng.sample(products, k=min(len(products), rng.randint(1, 3)))
                items: list[SaleItem] = []
                subtotal = Decimal("0.00")

                for idx, prod in enumerate(chosen):
                    base_qty = 1 + (products.index(prod) % 3)
                    # Slight recent uptick for beverages/snacks so moving average diverges visibly.
                    recent_boost = 1 if days_ago < 7 and "BEV" in prod.sku else 0
                    qty = max(1, rng.randint(base_qty, base_qty + 3) + recent_boost)
                    unit_price = Decimal(str(prod.selling_price))
                    line_total = _money(unit_price * qty)
                    subtotal += line_total
                    items.append(
                        SaleItem(
                            product_id=prod.id,
                            product_name=prod.name,
                            sku=prod.sku,
                            unit_symbol=getattr(prod, 'unit_symbol', None) or (getattr(getattr(prod, 'unit', None), 'symbol', None)),
                            quantity=qty,
                            unit_price=unit_price,
                            cost_price=Decimal(str(prod.cost_price)),
                            line_discount=Decimal("0.00"),
                            line_total=line_total,
                        )
                    )

                taxable = subtotal
                vat_amount = _money(taxable * vat_rate / Decimal("100"))
                total = _money(taxable + vat_amount)
                method = rng.choice(methods)
                ref = f"TX{created_at.year}{seq:05d}" if method == "MOBILE" else (f"CARD-{1000 + seq}" if method == "CARD" else None)

                sale = Sale(
                    # "DEMO-" can never clash with the numbers POS generates for real sales ("INV-...").
                    invoice_number=f"DEMO-{created_at.year}-{seq:05d}",
                    location_id=primary.id,
                    cashier_user_id=cashier_id,
                    cashier_name=cashier_name,
                    customer_name=rng.choice([None, None, "Walk-in Customer", "Rahim Uddin", "Nusrat Jahan"]),
                    status="COMPLETED",
                    subtotal=subtotal,
                    discount_type="NONE",
                    discount_value=Decimal("0.00"),
                    discount_amount=Decimal("0.00"),
                    taxable_amount=taxable,
                    vat_rate=vat_rate,
                    vat_amount=vat_amount,
                    total_amount=total,
                    amount_paid=total,
                    change_due=Decimal("0.00"),
                    notes="Demo historical sale (synthetic forecast seed)",
                    items=items,
                    payments=[SalePayment(method=method, amount=total, reference=ref)],
                    created_at=created_at,
                    updated_at=created_at,
                )
                db.add(sale)
                seq += 1

        db.commit()
        print(f"Seeded {seq - 1} demo historical sales over the past {DEMO_DAYS} days at {primary.name}.")
        print("Note: live products.stock_quantity was left unchanged.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_sales_demo()
