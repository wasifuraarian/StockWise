"""Authentication view.
MVC role: View. Renders the account and token the controller passes in.
"""

from app.models.user import User
from app.schemas.auth import AuthOut, UserOut
from app.views import bind


def render_user(user: User) -> dict:
    return bind(UserOut, user)


def render_auth(user: User, token: str) -> dict:
    return AuthOut(access_token=token, user=UserOut.model_validate(user)).model_dump(mode="json")
