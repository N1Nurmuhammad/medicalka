"""Abstract sender for delivering a user's verification/auth token.

Every delivery channel (email/SMTP, console, SMS, ...) implements `TokenSender`.
The rest of the app depends only on this interface, so adding or swapping a
channel is a one-file change (register it in __init__.get_token_sender).
"""

from abc import ABC, abstractmethod

from ...config import APP_BASE_URL


def build_verification_link(token: str) -> str:
    """Build the email-verification link the user follows to confirm."""
    return f"{APP_BASE_URL}/auth/verify-email?token={token}"


class TokenSender(ABC):
    """Interface every verification-token delivery channel must implement."""

    @abstractmethod
    def send(self, email: str, token: str) -> bool:
        """Deliver `token` to `email`. Returns True if actually dispatched.

        Implementations must not raise on the happy path; a real provider
        performs its SMTP/HTTP call here without leaking secrets into exceptions.
        """
        raise NotImplementedError
