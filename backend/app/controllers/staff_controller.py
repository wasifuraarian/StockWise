"""Shop & Staff Management controller - staff accounts (Feature 5).

MVC role: Controller. Only the owner creates accounts and assigns roles. The rules
here keep the business from locking itself out: the last active owner cannot be
demoted or disabled, and nobody can disable or demote their own account.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import CASHIER, OWNER, SHOP_MANAGER, STAFF_ROLES, WAREHOUSE_MANAGER
from app.core.security import hash_password
from app.models.location import Location
from app.models.user import User
from app.schemas.staff import PasswordReset, StaffCreate, StaffUpdate
from app.views.staff_view import render_staff, render_staff_member

ROLE_LABELS = {
    OWNER: "Owner",
    WAREHOUSE_MANAGER: "Warehouse manager",
    SHOP_MANAGER: "Shop manager",
    CASHIER: "Cashier",
}
ROLE_HELP = {
    OWNER: "Full access, including shops and staff accounts.",
    WAREHOUSE_MANAGER: "Warehouse stock, restock approval and dispatch, purchase orders.",
    SHOP_MANAGER: "Runs one shop: billing, voids, restock requests, returns.",
    CASHIER: "Rings up sales and processes returns at one shop.",
}


class StaffController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def options(self) -> dict:
        """GET /api/staff/options - roles and branches for the forms."""
        return {
            "roles": [
                {"value": role, "label": ROLE_LABELS[role], "help": ROLE_HELP[role]}
                for role in STAFF_ROLES
            ],
            "locations": [
                {"id": l.id, "name": l.name, "kind": l.kind, "is_primary": l.is_primary}
                for l in Location.all(self.db)
            ],
        }

    def index(
        self,
        *,
        search: str | None = None,
        role: str | None = None,
        location_id: int | None = None,
        active: bool | None = None,
    ) -> list[dict]:
        role = role.upper() if role else None
        if role and role not in STAFF_ROLES:
            raise ValidationError("Unknown role filter.")
        return render_staff(
            User.staff_listing(
                self.db,
                roles=STAFF_ROLES,
                search=search,
                role=role,
                location_id=location_id,
                active=active,
            )
        )

    def store(self, payload: StaffCreate) -> dict:
        if User.find_by_email(self.db, payload.email):
            raise ConflictError("An account with this email already exists.")
        location_id = self._location_for(payload.role, payload.location_id)
        user = User(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role=payload.role,
            location_id=location_id,
            phone=payload.phone,
            is_active=True,
        ).save(self.db)
        return render_staff_member(user)

    def update(self, user_id: int, payload: StaffUpdate, actor: User) -> dict:
        user = self._staff(user_id)
        changes = payload.model_dump(exclude_unset=True)
        clear_location = changes.pop("clear_location", False)

        new_role = changes.get("role", user.role)
        role_changed = new_role != user.role
        will_be_active = changes.get("is_active", user.is_active)

        if user.id == actor.id:
            if role_changed:
                raise ConflictError("You cannot change your own role. Ask another owner.")
            if will_be_active is False:
                raise ConflictError("You cannot disable your own account.")
        if user.role == OWNER and user.is_active and (role_changed or will_be_active is False):
            if User.count_active_with_role(self.db, OWNER) <= 1:
                raise ConflictError(
                    "This is the only active owner. Make someone else an owner first."
                )

        # Work out the branch the account will have after this change.
        if clear_location:
            wanted_location = None
        elif "location_id" in changes and changes["location_id"] is not None:
            wanted_location = changes["location_id"]
        else:
            wanted_location = user.location_id
        if role_changed or "location_id" in changes or clear_location:
            changes["location_id"] = self._location_for(new_role, wanted_location)

        if "full_name" in changes and changes["full_name"] is None:
            changes.pop("full_name")
        if "phone" in changes:
            changes["phone"] = changes["phone"] or None
        if "role" in changes and changes["role"] is None:
            changes.pop("role")
        if "is_active" in changes and changes["is_active"] is None:
            changes.pop("is_active")
        return render_staff_member(user.update(self.db, changes))

    def reset_password(self, user_id: int, payload: PasswordReset) -> dict:
        user = self._staff(user_id)
        user.update(self.db, {"password_hash": hash_password(payload.password)})
        return {"ok": True, "message": f"Password changed for {user.full_name}."}

    # ------------------------------------------------------------------ #
    def _staff(self, user_id: int) -> User:
        user = User.find(self.db, user_id)
        if user is None or (user.role or "").upper() not in STAFF_ROLES:
            raise NotFoundError(f"Staff account #{user_id} was not found.")
        return user

    def _location_for(self, role: str, location_id: int | None) -> int | None:
        """A shop manager or cashier works at one shop; a warehouse manager at a warehouse."""
        location = None
        if location_id is not None:
            location = Location.find(self.db, location_id)
            if location is None or not location.is_active:
                raise NotFoundError(f"Location #{location_id} was not found.")
        if role in (SHOP_MANAGER, CASHIER):
            if location is None or location.kind != "SHOP":
                raise ValidationError(f"Choose the shop where this {ROLE_LABELS[role].lower()} works.")
        elif role == WAREHOUSE_MANAGER:
            if location is not None and location.kind != "WAREHOUSE":
                raise ValidationError("A warehouse manager is assigned to a warehouse, not a shop.")
        return location.id if location else None
