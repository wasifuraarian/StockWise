"""Low-stock and expiry alert business rules (MVC Controller)."""

from sqlalchemy.orm import Session
from app.core.exceptions import NotFoundError, ValidationError
from app.models.alert import Alert
from app.views.alert_view import render_alerts

ALERT_TYPES = ("LOW_STOCK", "OUT_OF_STOCK", "EXPIRING", "EXPIRED")


class AlertController:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index(self, *, alert_type: str | None = None, unread_only: bool = False,
              include_resolved: bool = False) -> list[dict]:
        if alert_type and alert_type not in ALERT_TYPES:
            raise ValidationError(f"alert_type must be one of: {', '.join(ALERT_TYPES)}")
        return render_alerts(Alert.listing(self.db, alert_type=alert_type,
                                           unread_only=unread_only,
                                           include_resolved=include_resolved))

    def overview(self) -> dict:
        Alert.synchronize(self.db)
        return Alert.summary(self.db)

    def mark_read(self, alert_id: int) -> dict:
        alert = Alert.find(self.db, alert_id)
        if alert is None:
            raise NotFoundError(f"Alert #{alert_id} was not found")
        alert.update(self.db, {"is_read": True})
        return render_alerts([alert])[0]

    def mark_all_read(self) -> dict:
        Alert.synchronize(self.db)
        for alert in Alert.listing(self.db, unread_only=True):
            alert.is_read = True
        self.db.commit()
        return Alert.summary(self.db)
