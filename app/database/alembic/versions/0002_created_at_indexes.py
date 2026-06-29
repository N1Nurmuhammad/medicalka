"""add created_at indexes on posts and users

Revision ID: 0002_created_at_idx
Revises: 0001_initial
Create Date: 2026-06-30

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_created_at_idx"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # B-tree indexes for ordering (newest-first), date-range filters, and the
    # periodic cleanup tasks. (Substring search on title/content needs a
    # pg_trgm GIN index, not a B-tree, so it is intentionally not added here.)
    op.create_index("ix_posts_created_at", "posts", ["created_at"])
    op.create_index("ix_users_created_at", "users", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_users_created_at", table_name="users")
    op.drop_index("ix_posts_created_at", table_name="posts")
