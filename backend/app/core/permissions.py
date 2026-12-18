"""Role-based permissions shared by StockWise API routers."""

from fastapi import Depends

from app.core.dependencies import require_user
from app.core.exceptions import DomainError
from app.models.user import User


# Core user roles
OWNER = "OWNER"
WAREHOUSE_MANAGER = "WAREHOUSE_MANAGER"
SHOP_MANAGER = "SHOP_MANAGER"
CASHIER = "CASHIER"
SUPPLIER = "SUPPLIER"
DRIVER = "DRIVER"

ROLES = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER, CASHIER, SUPPLIER, DRIVER)


# Product Catalogue and Stock Count
CATALOGUE_EDITORS = (OWNER, WAREHOUSE_MANAGER)
COUNT_RECORDERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
COUNT_APPROVERS = (OWNER,)


# Demand Forecast
FORECAST_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)


# Shop Restock Orders
RESTOCK_VIEWERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)
RESTOCK_REQUESTERS = (OWNER, SHOP_MANAGER)
RESTOCK_APPROVERS = (OWNER, WAREHOUSE_MANAGER)
RESTOCK_DISPATCHERS = (OWNER, WAREHOUSE_MANAGER)
RESTOCK_RECEIVERS = (OWNER, WAREHOUSE_MANAGER, SHOP_MANAGER)


# POS Billing and Sales History
POS_VIEWERS = (OWNER, SHOP_MANAGER, CASHIER)
POS_OPERATORS = (OWNER, SHOP_MANAGER, CASHIER)
POS_VOIDERS = (OWNER, SHOP_MANAGER)


class ForbiddenError(DomainError):
    """The caller is signed in but their role is not allowed to do this."""

    status_code = 403


def require_roles(*roles: str, action: str = "do this"):
    """Router dependency: only the listed roles pass, everybody else gets a 403."""

    def checker(user: User = Depends(require_user)) -> User:
        if (user.role or CASHIER).upper() not in roles:
            allowed = " or ".join(role.replace("_", " ").title() for role in roles)
            article = "an" if allowed and allowed[0] in "AEIOU" else "a"
            raise ForbiddenError(f"Only {article} {allowed} can {action}.")
        return user

    return checker
