"""Console channel: logs the verification link instead of sending it.

Dev/fallback sender used when SMTP isn't configured — so the flow is usable
without a mail server (the token also comes back in the register response).
"""

import logging

from .base import TokenSender, build_verification_link

logger = logging.getLogger("notifications")


class ConsoleSender(TokenSender):
    """Prints the verification link rather than emailing it."""

    def send(self, email: str, token: str) -> bool:
        link = build_verification_link(token)
        logger.warning("[VERIFICATION] link for %s: %s", email, link)
        print(f"[VERIFICATION] link for {email}: {link}", flush=True)
        return True
