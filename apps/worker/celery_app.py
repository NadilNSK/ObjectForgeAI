"""
apps/worker/celery_app.py

Celery application instance configuration for ObjectForge AI.
Handles async reconstruction tasks, separate CPU/GPU queues,
dynamic queue discovery, and hardware-aware concurrency tuning.
"""

import os
from celery import Celery
from kombu import Queue
from apps.api.core.config import settings
from apps.worker.resources import detect_cuda_device

celery_app = Celery(
    "objectforge_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "apps.worker.tasks.ping",
        "apps.worker.tasks.reconstruction",
    ],
)

# Detect host hardware to establish queue assignments & concurrency limits
_cuda_info = detect_cuda_device()
_is_low_vram = _cuda_info.get("is_low_vram", True)
_has_gpu = _cuda_info.get("available", False)

# GPU worker concurrency: strictly 1 on <= 4 GB VRAM to eliminate VRAM collision
_gpu_concurrency = 1 if _has_gpu else 0
_cpu_concurrency = max(1, min(os.cpu_count() or 4, 8))

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3300,
    worker_concurrency=_cpu_concurrency,
    worker_prefetch_multiplier=1,
    task_queues=[
        Queue("default", routing_key="default"),
        Queue("cpu_queue", routing_key="cpu_queue"),
        Queue("gpu_queue", routing_key="gpu_queue"),
    ],
    task_default_queue="default",
    task_routes={
        "apps.worker.tasks.reconstruction.run_gpu_reconstruction": {"queue": "gpu_queue"},
        "apps.worker.tasks.reconstruction.run_cpu_reconstruction": {"queue": "cpu_queue"},
        "apps.worker.tasks.ping.ping": {"queue": "default"},
    },
)


def discover_worker_queues() -> list[str]:
    """
    Returns the optimal list of Celery queues this worker node should consume from,
    based on real hardware availability.
    """
    hw = detect_cuda_device()
    queues = ["cpu_queue", "default"]
    if hw.get("available"):
        queues.insert(0, "gpu_queue")
    return queues


if __name__ == "__main__":
    celery_app.start()
