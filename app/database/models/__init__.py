"""Models package: the declarative Base plus one module per entity.

Importing this package registers every model on `Base.metadata` (Alembic and
`create_all` rely on that), so add a new entity by creating `<entity>.py` and
re-exporting its classes here.
"""

from .base import Base
from .comment import Comment
from .like import Like
from .post import Post
from .user import User
from .verification import EmailVerificationToken

__all__ = ["Base", "Comment", "EmailVerificationToken", "Like", "Post", "User"]
