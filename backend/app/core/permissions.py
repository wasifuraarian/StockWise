"""Role-based permissions used across StockWise features.

MVC role: Router helper. Owned by Md. Wasifur Rahman (extended for POS, Restock, Forecast).

The roles come from the project requirement: owner, warehouse manager,
shop manager and cashier. Assigning roles to people is part of the
"Shop & Staff Management" feature; this module only *checks* them.
"""

from fastapi import Depends

from app.core.dependencies import require_user
from app.core.exceptions import DomainError
from app.models.user import User

OWNER = "OWNER"
WAREHOUSE_MANAGER = "WAREHOUSE_MANAGER"
SHOP_MANAGER = "SHOP_MANAGER"
CASHIER = "CASHIER"
# External logins (not shop staff): a supplier answering quotations and a delivery person.
SUPPLIER = "SUPPLIER"
DRIVER = "DRIVER"

ROLES = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, CASHIER, SUPPLIER, DRIVER)

# Who may add, edit and remove products.
CATALOGUE_EDITORS = (OWNER, WAREHOUSE_MANAGER)
# Who may enter a physical stock count.
COUNT_RECORDERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
# Who may approve or reject a stock adjustment.
COUNT_APPROVERS = (OWNER,)

# POS Billing
POS_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, CASHIER)
POS_OPERATORS = (OWNER, SHOP_MANAGER, CASHIER)
POS_VOIDERS = (OWNER, SHOP_MANAGER)

# Sales History & Customer Returns
HISTORY_VIEWERS = POS_VIEWERS
RETURN_PROCESSORS = (OWNER, SHOP_MANAGER, CASHIER)

# Shop & Staff Management: only the owner creates branches and staff accounts.
# Staff roles are the four shop roles; suppliers and drivers are outside people
# managed in Catalog and Fleet.
STAFF_ROLES = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, CASHIER)
STAFF_MANAGERS = (OWNER,)
SHOP_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)

# Shop Restock Orders
RESTOCK_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
RESTOCK_REQUESTERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
RESTOCK_APPROVERS = (OWNER, WAREHOUSE_MANAGER)
RESTOCK_DISPATCHERS = (OWNER, WAREHOUSE_MANAGER)
RESTOCK_RECEIVERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)

# Low Stock & Expiry Alerts
ALERT_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, CASHIER)
THRESHOLD_EDITORS = CATALOGUE_EDITORS  # minimum quantities per location
BATCH_EDITORS = COUNT_RECORDERS  # batches and their expiry dates

# Demand Forecasting & Reorder Suggestions
FORECAST_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)

# Supply Chain Dashboard: stock value, delivery times, sellers and supplier performance.
SUPPLY_CHAIN_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)

# Cross-location inventory view and stock transfers between locations.
INVENTORY_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
TRANSFER_OPERATORS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)


class ForbiddenError(DomainError):
    """The caller is signed in but their role is not allowed to do this."""

    status_code = 403


def ensure_own_location(user: User | None, location_id: int) -> None:
    """A shop manager may only act for the branch they are assigned to."""
    if user is not None and (user.role or CASHIER).upper() == SHOP_MANAGER and user.location_id != location_id:
        raise ForbiddenError("A shop manager can only do this for their own branch.")


def require_roles(*roles: str, action: str = "do this"):
    """Router dependency: only the listed roles pass, everybody else gets a 403."""

    def checker(user: User = Depends(require_user)) -> User:
        if (user.role or CASHIER).upper() not in roles:
            allowed = " or ".join(role.replace("_", " ").title() for role in roles)
            raise ForbiddenError(
                f"Only an {allowed} can {action}."
                if allowed[0] in "AEIOU"
                else f"Only a {allowed} can {action}."
            )
        return user

    return checker
