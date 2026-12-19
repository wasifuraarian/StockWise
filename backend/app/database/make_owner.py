r"""Give an account a role (default OWNER) - needed once, because registration does not set roles yet.

Usage (from the backend folder):
    .venv\Scripts\python.exe -m app.database.make_owner you@example.com
    .venv\Scripts\python.exe -m app.database.make_owner you@example.com WAREHOUSE_MANAGER
    .venv\Scripts\python.exe -m app.database.make_owner --first          (promotes the oldest account)
"""

import sys

from sqlalchemy import select

import app.models  # noqa: F401
from app.core.permissions import ROLES
from app.database.session import SessionLocal
from app.models.user import User


def _find_user(db, identifier: str):
    for attr in ("email", "username"):
        column = getattr(User, attr, None)
        if column is not None:
            user = db.scalar(select(User).where(column == identifier))
            if user is not None:
                return user
    return None


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    role = (args[1] if len(args) > 1 else "OWNER").upper()
    if role not in ROLES:
        print(f"Unknown role '{role}'. Choose one of: {', '.join(ROLES)}")
        return

    db = SessionLocal()
    try:
        if args[0] == "--first":
            user = db.scalars(select(User).order_by(User.id)).first()
        else:
            user = _find_user(db, args[0])
        if user is None:
            print("No matching account was found.")
            return
        user.role = role
        db.commit()
        label = getattr(user, "email", None) or getattr(user, "username", None) or user.full_name
        print(f"{label} is now {role}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
