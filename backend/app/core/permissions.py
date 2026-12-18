"""Role-based permissions used by the Product Catalogue and Stock Count features.

MVC role: Router helper. Owned by Md. Wasifur Rahman.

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


class ForbiddenError(DomainError):
    """The caller is signed in but their role is not allowed to do this."""

    status_code = 403


def require_roles(*roles: str, action: str = "do this"):
    """Router dependency: only the listed roles pass, everybody else gets a 403."""

    def checker(user: User = Depends(require_user)) -> User:
        if (user.role or CASHIER).upper() not in roles:
            allowed = " or ".join(role.replace("_", " ").title() for role in roles)
            raise ForbiddenError(f"Only an {allowed} can {action}." if allowed[0] in "AEIOU" else f"Only a {allowed} can {action}.")
        return user

    return checker
