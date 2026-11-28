"""Health controller.

MVC role: Controller. Reports whether the API can reach its database.
"""

from app.database.session import ping


class HealthController:
    def check(self) -> bool:
        """GET /api/health - True when the database is reachable."""
        return ping()
