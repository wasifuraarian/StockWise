"""Optional SMTP email receipt sender (standard library only).

MVC role: infrastructure. Skips cleanly when SMTP_HOST is not configured so
local POS checkouts never fail for lack of mail credentials.
"""

from email.message import EmailMessage
from email.utils import formataddr
import logging
import smtplib
import ssl

from app.core.config import settings

log = logging.getLogger("stockwise.mailer")


def send_receipt_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> tuple[str, str | None]:
    """Send a multipart receipt email.

    Returns (status, error_message) where status is one of:
    SENT | SKIPPED_NOT_CONFIGURED | FAILED
    """
    if not settings.smtp_configured:
        return ("SKIPPED_NOT_CONFIGURED", "SMTP is not configured in backend/.env.")

    sender_email = (settings.smtp_from_email or settings.smtp_user).strip()
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((settings.smtp_from_name.strip() or "StockWise", sender_email))
    message["To"] = to_email.strip()
    message.set_content(text_body, subtype="plain", charset="utf-8")
    message.add_alternative(html_body, subtype="html", charset="utf-8")

    host = settings.smtp_host.strip()
    port = int(settings.smtp_port)
    timeout = 12

    try:
        if settings.smtp_use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=timeout, context=context) as smtp:
                if settings.smtp_user.strip():
                    smtp.login(settings.smtp_user.strip(), settings.smtp_password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as smtp:
                smtp.ehlo()
                if settings.smtp_use_tls:
                    context = ssl.create_default_context()
                    smtp.starttls(context=context)
                    smtp.ehlo()
                if settings.smtp_user.strip():
                    smtp.login(settings.smtp_user.strip(), settings.smtp_password)
                smtp.send_message(message)
        return ("SENT", None)
    except Exception as exc:
        log.warning("Failed to email receipt to %s: %s", to_email, exc)
        return ("FAILED", str(exc)[:240])
