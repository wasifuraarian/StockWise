"""Create one demo sign-in account for every role (safe to run more than once).

Usage (from the backend folder):
    .venv\\Scripts\\python.exe -m app.database.seed_users

Accounts that already exist are left untouched, so running this never resets a
password. These are for local testing only - delete them before real use.
"""

from sqlalchemy import select

import app.models  # noqa: F401
from app.core.security import hash_password
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.location import Location
from app.models.user import User

PASSWORD = "Demo1234"

DEMO_USERS = (
    ("Demo Owner", "owner@stockwise.test", "OWNER"),
    ("Demo Warehouse Manager", "warehouse@stockwise.test", "WAREHOUSE_MANAGER"),
    ("Demo Shop Manager", "shop@stockwise.test", "SHOP_MANAGER"),
    ("Demo Cashier", "cashier@stockwise.test", "CASHIER"),
    ("Demo Supplier", "supplier@stockwise.test", "SUPPLIER"),
    ("Demo Driver", "driver@stockwise.test", "DRIVER"),
)


def seed_users() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Shop managers and cashiers belong to one shop branch.
        shop_id = db.scalar(
            select(Location.id).where(Location.kind == "SHOP", Location.is_active.is_(True)).order_by(Location.id)
        )
        for full_name, email, role in DEMO_USERS:
            existing = db.scalar(select(User).where(User.email == email))
            if existing is not None:
                if role in ("SHOP_MANAGER", "CASHIER") and existing.location_id is None and shop_id:
                    existing.location_id = shop_id
                    db.commit()
                    print(f"assigned {role:<18} {email} -> shop #{shop_id}")
                else:
                    print(f"exists   {role:<18} {email}")
                continue
            User(
                full_name=full_name,
                email=email,
                password_hash=hash_password(PASSWORD),
                role=role,
                location_id=shop_id if role in ("SHOP_MANAGER", "CASHIER") else None,
            ).save(db)
            print(f"created  {role:<18} {email}")
        print(f"\nPassword for new demo accounts: {PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_users()
