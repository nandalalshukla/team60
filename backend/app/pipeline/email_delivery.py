"""Send one explicitly reviewed campus handoff through the configured SMTP relay."""

import re
import smtplib
import ssl
from email.message import EmailMessage
from uuid import UUID

from app.core.config import Settings

MAILBOX = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def email_recipient(settings: Settings, contact_id: str) -> str | None:
    if not (
        settings.support_smtp_host
        and settings.support_smtp_user
        and settings.support_smtp_password.get_secret_value()
        and len(settings.support_email_gateway_token.get_secret_value()) >= 32
        and MAILBOX.fullmatch(settings.support_email_from)
    ):
        return None
    recipient = settings.support_email_recipients.get(contact_id, "")
    if not MAILBOX.fullmatch(recipient) or recipient.rsplit("@", 1)[-1].lower() == "northfield.edu.in":
        return None
    return recipient


def deliver_email(settings: Settings, recipient: str, subject: str, body: str, operation_id: UUID) -> None:
    message = EmailMessage()
    message["From"] = settings.support_email_from
    message["To"] = recipient
    message["Subject"] = subject
    sender_domain = settings.support_email_from.rsplit("@", 1)[-1]
    message["Message-ID"] = f"<{operation_id}@{sender_domain}>"
    message.set_content(body)

    tls = ssl.create_default_context()
    address = (settings.support_smtp_host, settings.support_smtp_port)
    if settings.support_smtp_mode == "tls":
        connection = smtplib.SMTP_SSL(*address, timeout=10, context=tls)
    else:
        connection = smtplib.SMTP(*address, timeout=10)
    try:
        if settings.support_smtp_mode == "starttls":
            connection.starttls(context=tls)
        connection.login(settings.support_smtp_user, settings.support_smtp_password.get_secret_value())
        connection.send_message(message)
    finally:
        connection.close()
