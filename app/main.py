"""
Mini social network — application entrypoint.

Thin assembly layer: wires the API router. The DB schema is managed by Alembic
migrations (run on container start via entrypoint.sh), not by the app at
runtime. A modular monolith — each feature is its own vertical slice:

  - app/api/<feature>/ -> router + views + schemas (+ service/deps for auth):
                          auth, users, posts, comments, likes, feed, admin
  - app/services/      -> cross-cutting helpers: security (JWT/bcrypt),
                          ratelimit, email (SMTP), cleanup
  - app/database/      -> models/ and repo/ (one module per entity), engine
  - app/workers/       -> Celery app + cleanup/email tasks (RabbitMQ broker)
  - app/config.py      -> environment-driven configuration

Secrets (JWT key, DB credentials, admin token) come from the environment only.
"""

from fastapi import FastAPI

from .api import api_router

app = FastAPI(
    title="Mini Social Network",
    version="1.0.0",
    description="Users, posts, comments, likes — JWT auth + email verification.",
)
app.include_router(api_router)
