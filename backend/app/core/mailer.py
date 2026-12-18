"""Optional SMTP email delivery for StockWise receipts.

Email is deliberately non-blocking for checkout: if SMTP is not configured or
delivery fails, the sale remains saved and the caller receives a status/error.
"""
from email.message import EmailMessage
import smtplib
import ssl

from app.core.config import settings


def send_receipt_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> tuple[str, str | None]:
    """Send a receipt and return (status, error_message).

    Status is SENT, SKIPPED, or FAILED. SMTP credentials are optional.
    """
    recipient = (to_email or "").strip()
    if not recipient:
        return "SKIPPED", "No recipient email address was provided."

    if not settings.smtp_configured:
        return "SKIPPED", "Email is not configured. Set SMTP settings in backend/.env."

    from_email = (settings.smtp_from_email or settings.smtp_user or "").strip()
    if not from_email:
        return "SKIPPED", "SMTP sender email is not configured."

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = (
        f"{settings.smtp_from_name} <{from_email}>"
        if settings.smtp_from_name
        else from_email
    )
    message["To"] = recipient
    message.set_content(text_body or "")
    message.add_alternative(html_body or "", subtype="html")

    try:
        if settings.smtp_use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                context=context,
                timeout=20,
            ) as server:
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=20,
            ) as server:
                server.ehlo()
                if settings.smtp_use_tls:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
        return "SENT", None
    except (OSError, smtplib.SMTPException, ssl.SSLError) as exc:
        return "FAILED", f"Could not send receipt email: {exc}"
