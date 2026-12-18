"""Authentication controller.
MVC role: Controller. Registration, sign-in and "who am I" rules live here.
"""

import time

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    TooManyAttemptsError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    dummy_hash,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.views.auth_view import render_auth, render_user

MAX_FAILURES = 5
LOCK_SECONDS = 60

# email -> (failed attempts, time of the first failure). Kept in memory: it only
# needs to slow down password guessing on this one local server.
_failures: dict[str, tuple[int, float]] = {}


def _label(role: str) -> str:
    return role.replace("_", " ").title()


class AuthController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def register(self, payload: RegisterRequest) -> dict:
        """POST /api/auth/register - create an account and sign it in."""
        if User.find_by_email(self.db, payload.email):
            raise ConflictError("An account with this email already exists. Try signing in.")
        user = User(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            # The very first account runs the business; later accounts get a
            # role from the owner (Shop & Staff Management).
            role="OWNER" if User.count_all(self.db) == 0 else "CASHIER",
        ).save(self.db)
        user.record_login(self.db)
        return render_auth(user, create_access_token(user.id))

    def login(self, payload: LoginRequest) -> dict:
        """POST /api/auth/login - check the password and issue a token."""
        self._ensure_not_locked(payload.email)
        user = User.find_by_email(self.db, payload.email)
        # Always run one hash check so unknown emails cost the same time.
        valid = verify_password(payload.password, user.password_hash if user else dummy_hash())
        if not user or not valid:
            self._remember_failure(payload.email)
            raise UnauthorizedError("Incorrect email or password.")
        if not user.is_active:
            raise UnauthorizedError("This account has been disabled.")
        _failures.pop(payload.email, None)
        self._check_login_as(user, payload.login_as)
        user.record_login(self.db)
        return render_auth(user, create_access_token(user.id))

    @staticmethod
    def _check_login_as(user: User, login_as: str | None) -> None:
        """The 'Sign in as' choice must match the account's real role exactly.

        The role always comes from the database; the choice can only be refused,
        it never grants anything. This runs after the password was verified.
        """
        if login_as is None:
            return
        actual = (user.role or "CASHIER").upper()
        if actual != login_as:
            raise UnauthorizedError(
                f"This account is registered as {_label(actual)}, not {_label(login_as)}. "
                f"Choose \"{_label(actual)}\" to sign in."
            )

    def me(self, user: User) -> dict:
        """GET /api/auth/me - the account behind the current token."""
        return render_user(user)

    # -- sign-in throttling --------------------------------------------------
    def _ensure_not_locked(self, email: str) -> None:
        count, first = _failures.get(email, (0, 0.0))
        if count and time.monotonic() - first > LOCK_SECONDS:
            _failures.pop(email, None)
            return
        if count >= MAX_FAILURES:
            wait = max(1, int(LOCK_SECONDS - (time.monotonic() - first)))
            raise TooManyAttemptsError(
                f"Too many failed attempts. Try again in {wait} seconds."
            )

    def _remember_failure(self, email: str) -> None:
        count, first = _failures.get(email, (0, time.monotonic()))
        _failures[email] = (count + 1, first)
