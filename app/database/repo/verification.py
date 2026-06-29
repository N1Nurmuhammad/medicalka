"""Data access for the `email_verification_tokens` table."""

from sqlalchemy import select

from ..models import EmailVerificationToken
from .base import _SessionRepo


class VerificationTokenRepo(_SessionRepo):
    def add(self, token: EmailVerificationToken) -> EmailVerificationToken:
        self.session.add(token)
        return token

    async def get_by_token(self, token: str) -> EmailVerificationToken | None:
        rows = await self.session.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.token == token)
        )
        return rows.scalar_one_or_none()
