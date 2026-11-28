"""Domain errors raised by MVC controllers.

The API layer registers one handler per error family (see `app/main.py`) and turns
these into HTTP responses, which keeps controller business logic independent of HTTP response formatting.
"""


class DomainError(Exception):
    """Base class for a business rule violation."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class ValidationError(DomainError):
    """The request is well formed but breaks a rule (duplicates, empty order...)."""

    status_code = 400


class NotFoundError(DomainError):
    """A referenced record does not exist."""

    status_code = 404


class ConflictError(DomainError):
    """The request clashes with the current state of the data."""

    status_code = 409


class UnauthorizedError(DomainError):
    """The caller is not signed in, or the sign-in is wrong or has expired."""

    status_code = 401


class TooManyAttemptsError(DomainError):
    """Too many failed sign-ins in a short time."""

    status_code = 429
