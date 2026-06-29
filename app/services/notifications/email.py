"""Email channel: delivers the verification token via SMTP (bonus).

Kept deliberately simple (stdlib smtplib, no production-grade retries). Returns
False when SMTP is not configured, so callers degrade gracefully.
"""

import smtplib
from email.message import EmailMessage

from ... import config
from .base import TokenSender, build_verification_link


class EmailSender(TokenSender):
    """Sends the verification link to the user's email over SMTP."""

    def send(self, email: str, token: str) -> bool:
        if not config.SMTP_HOST:
            return False

        link = build_verification_link(token)
        msg = EmailMessage()
        msg["Subject"] = "Verify your email"
        msg["From"] = config.EMAIL_FROM
        msg["To"] = email
        msg.set_content(
            "Welcome! Please verify your email by opening this link:\n\n"
            f"{link}\n\nThe link expires in "
            f"{config.EMAIL_VERIFICATION_TTL_HOURS} hours."
        )

        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as smtp:
            if config.SMTP_USE_TLS:
                smtp.starttls()
            if config.SMTP_USER:
                smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(msg)
        return True
