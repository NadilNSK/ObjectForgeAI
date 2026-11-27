"""
apps/worker/celery_app.py

Celery application instance configuration for ObjectForge AI.
Handles async reconstruction tasks, health pings, and resource monitoring.
"""

from celery import Celery
from apps.api.core.config import settings

celery_app = Celery(
    "objectforge_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "apps.worker.tasks.ping",
        "apps.worker.tasks.reconstruction",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3300,
    worker_concurrency=settings.WORKER_CONCURRENCY,
    worker_prefetch_multiplier=1,
)

if __name__ == "__main__":
    celery_app.start()
