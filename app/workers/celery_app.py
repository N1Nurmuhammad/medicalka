"""Celery application + Beat schedule.

Run the worker:   celery -A app.workers.celery_app.celery worker -l info
Run the beat:     celery -A app.workers.celery_app.celery beat -l info

Both are wired as separate services in docker-compose.yml. The broker is
RabbitMQ (amqp) with an rpc result backend — see app/config.py. The schedule
fires the unverified-user cleanup every CLEANUP_INTERVAL_SECONDS, plus an
old-post cleanup when POST_TTL_DAYS > 0 (bonus).
"""

from celery import Celery

from ..config import (
    CELERY_BROKER_URL,
    CELERY_RESULT_BACKEND,
    CLEANUP_INTERVAL_SECONDS,
    POST_CLEANUP_INTERVAL_SECONDS,
    POST_TTL_DAYS,
    TIMEZONE,
)

celery = Celery(
    "social",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

beat_schedule = {
    "cleanup-unverified-users": {
        "task": "app.workers.tasks.cleanup_unverified_users_task",
        "schedule": float(CLEANUP_INTERVAL_SECONDS),
    }
}

# Bonus: schedule post-TTL cleanup only when enabled (POST_TTL_DAYS > 0).
if POST_TTL_DAYS > 0:
    beat_schedule["cleanup-old-posts"] = {
        "task": "app.workers.tasks.cleanup_old_posts_task",
        "schedule": float(POST_CLEANUP_INTERVAL_SECONDS),
    }

celery.conf.update(
    task_track_started=True,
    # Beat schedules (and any crontab entries) are interpreted in this zone;
    # messages still carry UTC timestamps internally (enable_utc).
    timezone=TIMEZONE,
    enable_utc=True,
    # Keep retrying the broker at startup (worker/beat may boot just before
    # RabbitMQ is reachable); also silences a Celery 6 deprecation warning.
    broker_connection_retry_on_startup=True,
    beat_schedule=beat_schedule,
)
