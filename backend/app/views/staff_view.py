"""View serializers for Shop & Staff Management (MVC: View)."""

from app.models.location import Location
from app.models.user import User


def render_staff_member(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": (user.role or "CASHIER").upper(),
        "phone": user.phone,
        "is_active": bool(user.is_active),
        "location_id": user.location_id,
        "location_name": user.location_name,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def render_staff(users: list[User]) -> list[dict]:
    return [render_staff_member(u) for u in users]


def render_shop(
    location: Location,
    *,
    staff_count: int = 0,
    units_in_stock: int = 0,
) -> dict:
    return {
        "id": location.id,
        "name": location.name,
        "kind": location.kind,
        "is_primary": bool(location.is_primary),
        "is_active": bool(location.is_active),
        "address": location.address,
        "phone": location.phone,
        "staff_count": staff_count,
        "units_in_stock": units_in_stock,
        "created_at": location.created_at.isoformat() if location.created_at else None,
    }
