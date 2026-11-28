"""Request dependencies shared by the routers (MVC: Router helpers)."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User

# auto_error=False so a missing header becomes our own 401 JSON message.
_bearer = HTTPBearer(auto_error=False)


def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Return the signed-in user, or answer 401 when there is none."""
    if credentials is None:
        raise UnauthorizedError("Sign in to continue.")
    user_id = decode_access_token(credentials.credentials)
    user = User.find(db, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        raise UnauthorizedError("Your session has expired. Please sign in again.")
    return user
