"""Driver controller.

MVC role: Controller. Owned by Mehedi Hasan Somoy - "Vehicle & Driver Management".
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import hash_password
from app.models.fleet import Driver
from app.models.user import User
from app.schemas.fleet import DriverCreate, DriverUpdate
from app.views.fleet_view import render_accounts, render_driver, render_drivers

UNASSIGNABLE_STATUSES = ("ON_LEAVE", "INACTIVE")


class DriverController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(
        self, *, search: str | None = None, status_filter: str | None = None
    ) -> list[dict]:
        """GET /api/fleet/drivers."""
        return render_drivers(
            Driver.all(self.db, search=search, status_filter=status_filter)
        )

    def accounts(self) -> list[dict]:
        """GET /api/fleet/driver-accounts - sign-in accounts a driver can be linked to."""
        return render_accounts(Driver.driver_accounts(self.db))

    def store(self, payload: DriverCreate) -> dict:
        """POST /api/fleet/drivers."""
        data = payload.model_dump()
        if Driver.license_exists(self.db, data["license_number"]):
            raise ConflictError(
                f"License '{data['license_number']}' is already registered"
            )
        self._check_account(data.get("user_id"))
        self._create_login(data, data["full_name"])
        return render_driver(Driver(**data).save(self.db))

    def update(self, driver_id: int, payload: DriverUpdate) -> dict:
        """PATCH /api/fleet/drivers/{id}."""
        driver = self._driver(driver_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("license_number") and Driver.license_exists(
            self.db, data["license_number"], exclude_id=driver.id
        ):
            raise ConflictError(
                f"License '{data['license_number']}' is already registered"
            )
        self._check_account(data.get("user_id"), exclude_id=driver.id)
        if data.get("status") in UNASSIGNABLE_STATUSES:
            vehicle = Driver.assigned_vehicle(self.db, driver.id)
            if vehicle is not None:
                raise ConflictError(
                    f"Driver is assigned to vehicle {vehicle.plate_number}. "
                    "Unassign the driver before changing the status."
                )
        self._create_login(data, data.get("full_name") or driver.full_name)
        return render_driver(driver.update(self.db, data))

    def destroy(self, driver_id: int) -> None:
        """DELETE /api/fleet/drivers/{id}."""
        driver = self._driver(driver_id)
        vehicle = Driver.assigned_vehicle(self.db, driver.id)
        if vehicle is not None:
            raise ConflictError(
                f"Driver is assigned to vehicle {vehicle.plate_number}. Unassign first."
            )
        driver.delete(self.db)

    def _create_login(self, data: dict, full_name: str) -> None:
        """Give this driver their own DRIVER sign-in account and link it."""
        email = data.pop("login_email", None)
        password = data.pop("login_password", None)
        if not email:
            return
        if User.find_by_email(self.db, email):
            raise ConflictError("An account with this email already exists")
        user = User(
            full_name=full_name, email=email, password_hash=hash_password(password), role="DRIVER"
        ).save(self.db)
        data["user_id"] = user.id

    def _check_account(self, user_id: int | None, exclude_id: int | None = None) -> None:
        """A driver may only be linked to an existing DRIVER account nobody else uses."""
        if user_id is None:
            return
        if user_id not in {account.id for account in Driver.driver_accounts(self.db)}:
            raise ValidationError("That account does not exist or does not have the Driver role")
        other = Driver.for_user(self.db, user_id)
        if other is not None and other.id != exclude_id:
            raise ConflictError(f"That account is already linked to driver '{other.full_name}'")

    def _driver(self, driver_id: int) -> Driver:
        driver = Driver.find(self.db, driver_id)
        if driver is None:
            raise NotFoundError(f"Driver #{driver_id} was not found")
        return driver
