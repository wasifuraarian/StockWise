r"""Idempotent schema migration for POS Billing, Restock Orders, Demand Forecast,
Customer Returns and Shop & Staff Management.

Safe to run repeatedly on both MySQL 8.0 and MariaDB 10.4+ (XAMPP).

Usage (from the backend folder):
    .venv\Scripts\python.exe -m app.database.migrate
"""

from sqlalchemy import inspect, text

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import engine


RESTOCK_ORDER_COLUMNS = [
    ("location_id", "INT NULL", "fk_restock_orders_location", "locations(id)", "SET NULL"),
    ("source_location_id", "INT NULL", "fk_restock_orders_source_location", "locations(id)", "SET NULL"),
    ("shipment_id", "INT NULL", "fk_restock_orders_shipment", "shipments(id)", "SET NULL"),
    ("expected_date", "DATE NULL", None, None, None),
    ("approved_by", "VARCHAR(80) NULL", None, None, None),
    ("approved_at", "DATETIME NULL", None, None, None),
    ("dispatched_by", "VARCHAR(80) NULL", None, None, None),
    ("dispatched_at", "DATETIME NULL", None, None, None),
    ("received_by", "VARCHAR(80) NULL", None, None, None),
    ("received_at", "DATETIME NULL", None, None, None),
]

RESTOCK_ITEM_COLUMNS = [
    ("approved_quantity", "INT NULL"),
    ("dispatched_quantity", "INT NOT NULL DEFAULT 0"),
    ("received_quantity", "INT NOT NULL DEFAULT 0"),
]


def _existing_columns(conn, table_name: str) -> set[str]:
    inspector = inspect(conn)
    if not inspector.has_table(table_name):
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


def _existing_fks(conn, table_name: str) -> set[str]:
    inspector = inspect(conn)
    if not inspector.has_table(table_name):
        return set()
    return {fk["name"] for fk in inspector.get_foreign_keys(table_name) if fk.get("name")}


def _existing_indexes(conn, table_name: str) -> set[str]:
    inspector = inspect(conn)
    if not inspector.has_table(table_name):
        return set()
    return {idx["name"] for idx in inspector.get_indexes(table_name) if idx.get("name")}


def _add_column(conn, table: str, column: str, ddl: str) -> bool:
    """ALTER TABLE ... ADD COLUMN only when it is missing. Returns True when it was added."""
    if column in _existing_columns(conn, table):
        return False
    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN `{column}` {ddl}"))
    print(f"  + {table}.{column}")
    return True


def migrate() -> None:
    # 1. Create any brand-new tables (sales, sale_items, sale_payments, etc.)
    Base.metadata.create_all(bind=engine)
    print("Checked/created base tables via SQLAlchemy metadata.")

    with engine.begin() as conn:
        # 1b. The new statuses (DISPATCHED, PARTIALLY_RECEIVED) will not fit an old ENUM column.
        inspector = inspect(conn)
        if inspector.has_table("restock_orders"):
            status_col = next(
                (c for c in inspector.get_columns("restock_orders") if c["name"] == "status"), None
            )
            if status_col is not None and str(status_col["type"]).upper().startswith("ENUM"):
                conn.execute(
                    text(
                        "ALTER TABLE restock_orders "
                        "MODIFY `status` VARCHAR(20) NOT NULL DEFAULT 'PENDING'"
                    )
                )
                print("  * restock_orders.status converted from ENUM to VARCHAR(20)")

        # 2. Add new columns to restock_orders if missing
        order_cols = _existing_columns(conn, "restock_orders")
        order_fks = _existing_fks(conn, "restock_orders")
        order_idxs = _existing_indexes(conn, "restock_orders")
        for col_name, col_ddl, fk_name, fk_target, on_delete in RESTOCK_ORDER_COLUMNS:
            if col_name not in order_cols:
                conn.execute(text(f"ALTER TABLE restock_orders ADD COLUMN `{col_name}` {col_ddl}"))
                print(f"  + restock_orders.{col_name}")
                idx_name = f"ix_restock_orders_{col_name}"
                if idx_name not in order_idxs:
                    conn.execute(text(f"ALTER TABLE restock_orders ADD INDEX `{idx_name}` (`{col_name}`)"))
                    order_idxs.add(idx_name)
                if fk_name and fk_name not in order_fks:
                    conn.execute(
                        text(
                            f"ALTER TABLE restock_orders "
                            f"ADD CONSTRAINT `{fk_name}` FOREIGN KEY (`{col_name}`) "
                            f"REFERENCES {fk_target} ON DELETE {on_delete}"
                        )
                    )
                    order_fks.add(fk_name)
                    print(f"  + FK {fk_name}")

        # 3. Add new columns to restock_items if missing
        item_cols = _existing_columns(conn, "restock_items")
        for col_name, col_ddl in RESTOCK_ITEM_COLUMNS:
            if col_name not in item_cols:
                conn.execute(text(f"ALTER TABLE restock_items ADD COLUMN `{col_name}` {col_ddl}"))
                print(f"  + restock_items.{col_name}")

        # 4. Backfill location_id on legacy restock_orders where shop_name matches a location
        updated = conn.execute(
            text(
                "UPDATE restock_orders ro "
                "JOIN locations l ON LOWER(TRIM(ro.shop_name)) = LOWER(TRIM(l.name)) "
                "SET ro.location_id = l.id "
                "WHERE ro.location_id IS NULL"
            )
        )
        if updated.rowcount:
            print(f"  * Backfilled location_id on {updated.rowcount} legacy restock order(s).")

        # 5. Backfill approved_quantity / received_quantity on already-terminal legacy orders
        conn.execute(
            text(
                "UPDATE restock_items ri "
                "JOIN restock_orders ro ON ro.id = ri.order_id "
                "SET ri.approved_quantity = ri.quantity "
                "WHERE ri.approved_quantity IS NULL "
                "AND ro.status IN ('APPROVED', 'ORDERED', 'DISPATCHED', 'PARTIALLY_RECEIVED', 'RECEIVED')"
            )
        )
        conn.execute(
            text(
                "UPDATE restock_items ri "
                "JOIN restock_orders ro ON ro.id = ri.order_id "
                "SET ri.received_quantity = ri.quantity "
                "WHERE ri.received_quantity = 0 AND ro.status = 'RECEIVED'"
            )
        )

        # 6. Shop & Staff Management: branch contact details and each person's branch.
        _add_column(conn, "locations", "address", "VARCHAR(255) NULL")
        _add_column(conn, "locations", "phone", "VARCHAR(30) NULL")
        _add_column(conn, "users", "phone", "VARCHAR(30) NULL")
        if _add_column(conn, "users", "location_id", "INT NULL"):
            conn.execute(text("ALTER TABLE users ADD INDEX `ix_users_location_id` (`location_id`)"))
            conn.execute(
                text(
                    "ALTER TABLE users ADD CONSTRAINT `fk_users_location` "
                    "FOREIGN KEY (`location_id`) REFERENCES locations(id) ON DELETE SET NULL"
                )
            )
            print("  + FK fk_users_location")

    print("Migration complete.")


if __name__ == "__main__":
    migrate()
