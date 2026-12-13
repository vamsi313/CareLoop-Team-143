import logging
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.system import EmailOutbox

logger = logging.getLogger("careloop.email")


def queue_and_send_email(
    db: Session,
    *,
    recipient_email: str,
    subject: str,
    body: str,
    category: str,
) -> EmailOutbox:
    """Send email via configured SMTP (MailHog in Docker) or fall back to EmailOutbox + console log.

    Never includes sensitive student clinical/mood/crisis details in email subject or body.
    """
    settings = get_settings()
    status = "logged"
    sent_at: datetime | None = None

    if settings.SMTP_ENABLED:
        try:
            msg = EmailMessage()
            msg["From"] = settings.SMTP_FROM
            msg["To"] = recipient_email
            msg["Subject"] = subject
            msg.set_content(body)
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=3) as smtp:
                smtp.send_message(msg)
            status = "sent"
            sent_at = datetime.now(UTC)
        except Exception as exc:
            logger.warning("SMTP delivery failed (%s); recorded in EmailOutbox fallback", type(exc).__name__)
            status = "logged"

    logger.info("[EMAIL:%s] to=%s subject=%s", status, recipient_email, subject)
    row = EmailOutbox(
        recipient_email=recipient_email,
        subject=subject,
        body=body,
        category=category,
        status=status,
        sent_at=sent_at,
    )
    db.add(row)
    db.flush()
    return row
