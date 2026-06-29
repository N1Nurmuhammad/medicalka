# Mini Social Network — Backend

A small social-network backend: users, posts, comments, likes, JWT auth,
email verification, and background cleanup of stale unverified users.

Built with **FastAPI + PostgreSQL (async SQLAlchemy) + Alembic + Celery/RabbitMQ**,
deployed via **Docker Compose**.

## Port

**http://localhost:8000** — interactive API docs at **/docs** (Swagger / OpenAPI).

## Run (one command)

```bash
cp .env.example .env        # adjust secrets if you like
docker compose up --build
```

This starts six services: `db` (Postgres), `rabbitmq` (broker; management UI at
http://localhost:15672, guest/guest), `redis` (login rate-limit + JWT-denylist
store), `app` (FastAPI), `worker` (Celery), and `beat` (Celery scheduler). On
startup `entrypoint.sh` runs
`alembic upgrade head` (with retry) before launching uvicorn, so the schema is
always current.

Then open http://localhost:8000/docs.

## Project structure

A modular monolith: each feature is a **vertical-slice package** under `app/api/`
(its own `router` + `views` + `schemas`, plus `service`/`deps` for auth).

```
app/
  main.py              # entrypoint: assembles the API router
  config.py            # all env-driven configuration
  api/
    common.py          # shared Page[T] envelope + validation patterns
    health.py
    auth/              # router.py views.py schemas.py service.py deps.py
    users/             # router.py views.py schemas.py
    posts/             # router.py views.py schemas.py
    comments/          # router.py views.py schemas.py
    likes/             # router.py views.py
    feed/              # router.py views.py schemas.py
    admin/             # router.py views.py
  services/            # cross-cutting helpers
    security.py        # bcrypt password hashing + JWT encode/decode
    ratelimit.py       # Redis-backed login bruteforce protection
    notifications/     # TokenSender ABC + EmailSender / ConsoleSender
    cleanup.py         # delete stale unverified users / old posts
  database/
    config.py          # async engine + session factory
    models/            # base.py + one module per entity (user, post, ...)
    repo/              # base.py (BaseRepo + get_repo) + one repo per entity
    alembic/           # migrations (env.py reads DATABASE_URL from env)
  workers/
    celery_app.py      # Celery app + beat schedule (RabbitMQ broker)
    tasks.py           # cleanup + verification-email tasks
alembic.ini            # points script_location at app/database/alembic
tests/                 # pytest: auth, permissions, likes, verification, cleanup
docker-compose.yml     # app + db + rabbitmq + redis + worker + beat
Dockerfile, entrypoint.sh, requirements.txt
```

The codebase is layered: **api (router/views) → service → repository → models**.
Views stay thin; auth business logic lives in `app/api/auth/service.py`,
cross-cutting helpers in `app/services/`; all data access goes through `repo`.
Each feature `__init__.py` imports its `views` module, which registers the
endpoints onto that feature's `router`.

## API overview

**All endpoints are served under the versioned prefix `/api/v1`** (e.g.
`POST /api/v1/auth/login`). The paths below omit the prefix for brevity.

Auth & users
- `POST /auth/register` — create an unverified user; returns the user + a
  verification token (no real SMTP, per the task).
- `POST /auth/login` — email + password → JWT **access + refresh** token pair.
- `POST /auth/refresh` — exchange a refresh token for a fresh pair (rotation:
  the old refresh token is single-use and revoked on use, so replay → 401).
- `POST /auth/logout` — revoke the current access token (and, if supplied in the
  body, the refresh token) via the Redis denylist — real logout for stateless JWTs.
- `POST /auth/logout-all` — "log out everywhere": bumps the user's token version
  (a **Redis** counter) so every access **and** refresh token ever issued to them
  is instantly invalid. Token validation reads this from Redis — never the DB.
- `GET  /auth/me` — current user (Bearer token).
- `GET  /auth/verify-email?token=...` — verify email, sets `is_verified=true`.
- `PATCH /users/me` — edit `full_name` / `username`.

Posts / comments / likes
- `GET    /posts` — paginated list; `search`, `date_from`, `date_to` filters.
- `POST   /posts` — create (verified only).
- `GET    /posts/{id}` — detail with comments.
- `PATCH  /posts/{id}` / `DELETE /posts/{id}` — author only.
- `GET/POST /posts/{id}/comments`, `DELETE /posts/{id}/comments/{comment_id}`.
- `POST/DELETE /posts/{id}/like` — can't like your own post; one like per post.

Feed & admin
- `GET /feed` (alias `/all`) — paginated users with their posts and per-post
  like user-ids (TZ 1.5).
- `POST /admin/cleanup-unverified` — technical handle guarded by the
  `X-Admin-Token` header; `?background=true` enqueues the Celery task.

### Example requests

```bash
# register
curl -s localhost:8000/api/v1/auth/register -H 'content-type: application/json' \
  -d '{"email":"a@ex.com","username":"alice","full_name":"Alice A","password":"supersecret123"}'

# verify (token from the register response)
curl -s "localhost:8000/api/v1/auth/verify-email?token=PASTE_TOKEN"

# login -> token
TOKEN=$(curl -s localhost:8000/api/v1/auth/login -H 'content-type: application/json' \
  -d '{"email":"a@ex.com","password":"supersecret123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# create a post
curl -s localhost:8000/api/v1/posts -H "authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' -d '{"title":"hello there","content":"first post"}'
```

## Access control (TZ 1.4)

- **Unverified** users can log in, browse posts, and like posts — but cannot
  create posts or comments (`403`).
- **Verified** users can create/edit/delete their own posts and comments.
- Users may only edit/delete their own entities (`403` otherwise; `404` if the
  entity doesn't exist, `401` if unauthenticated).

## Background tasks (TZ 1.11)

Cleanup of expired unverified users runs through Celery, not just a sync handle:

- **`beat`** schedules `cleanup_unverified_users_task` every
  `CLEANUP_INTERVAL_SECONDS`.
- **`worker`** executes it: deletes users with `is_verified=false` older than
  `UNVERIFIED_USER_TTL_HOURS`.
- The same logic is reachable synchronously via
  `POST /admin/cleanup-unverified` (or `?background=true` to enqueue it).
- When `POST_TTL_DAYS>0`, a second periodic task (`cleanup_old_posts_task`)
  deletes posts older than that many days (bonus).

## Migrations

Alembic owns the schema. To change it: edit a model, then

```bash
alembic revision --autogenerate -m "describe change"
```

and commit the new file in `app/database/alembic/versions/`. The DB URL comes
from `DATABASE_URL` (env), never from `alembic.ini`.

## Bonus features

All optional items from the task are implemented:

- **CI (GitHub Actions)** — `.github/workflows/ci.yml`: installs deps, runs
  `ruff check`, `ruff format --check`, the full test suite, and a Docker build.
- **pre-commit hooks** — `.pre-commit-config.yaml` with ruff (lint + format) and
  basic hygiene hooks. Run `pre-commit install` once to enable.
- **Real email sending** — pluggable delivery behind an abstract `TokenSender`
  (`app/services/notifications/base.py`): `EmailSender` sends the verification
  link over SMTP, `ConsoleSender` logs it (dev fallback). Set `EMAIL_ENABLED=true`
  plus the `SMTP_*` vars; on registration the token is delivered via a Celery
  task (`send_verification_email_task`) instead of being returned in the body.
- **Post TTL** — set `POST_TTL_DAYS>0` to auto-delete posts older than N days.
  A `cleanup_old_posts_task` is then scheduled by beat every
  `POST_CLEANUP_INTERVAL_SECONDS`.
- **Bruteforce protection** — login is rate-limited per (IP, email), backed by
  **Redis** so the limit holds across all API workers (atomic `INCR` + TTL lock
  key): `LOGIN_MAX_ATTEMPTS` failures within `LOGIN_WINDOW_SECONDS` lock the key
  for `LOGIN_LOCKOUT_SECONDS` (HTTP 429). See `app/services/ratelimit.py`.
- **Improved Docker** — multi-stage build (deps compiled in a builder stage,
  only the installed packages + app copied into the slim runtime image).
- **API docs** — auto-generated **Swagger/OpenAPI** at `/docs` (plus `/redoc`
  and the raw schema at `/openapi.json`), straight from the route + Pydantic
  definitions — try any endpoint interactively from the browser.
- **Extra tests** — access-control, like rules, email verification, stale-user
  cleanup, post TTL, pagination/search, feed structure, and rate limiting.

## Tests

```bash
pip install -r requirements-dev.txt
pytest          # 23 tests
ruff check .    # lint
ruff format --check .
```

Tests run against an in-memory SQLite database (the models use portable types),
so no Postgres or broker is needed. They cover registration (success +
duplicate email/username + validation), login (success + wrong password),
protected-endpoint access with valid/invalid/missing tokens, access-control
rules, like rules, email verification, stale-user cleanup, post TTL,
pagination/search, the feed structure, and login rate limiting.

## Configuration

All configuration is environment-driven (see `.env.example`). Secrets — the JWT
secret, DB credentials, admin token, and SMTP password — live only in `.env`
(gitignored) and are never hardcoded in source or `docker-compose.yml`.

Runtime dependencies are pinned in `requirements.txt`; test/lint tooling lives
in `requirements-dev.txt`.
