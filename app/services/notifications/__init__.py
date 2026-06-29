"""Token-sender factory.

Resolves the delivery channel for a user's verification token. EmailSender is
used when SMTP is configured; otherwise the ConsoleSender logs the link (dev).
Add a channel by implementing TokenSender and selecting it here.
"""

from ... import config
from .base import TokenSender, build_verification_link
from .console import ConsoleSender
from .email import EmailSender


def get_token_sender() -> TokenSender:
    """Return the configured token sender (EmailSender if SMTP is set up)."""
    if config.SMTP_HOST:
        return EmailSender()
    return ConsoleSender()


__all__ = [
    "ConsoleSender",
    "EmailSender",
    "TokenSender",
    "build_verification_link",
    "get_token_sender",
]
