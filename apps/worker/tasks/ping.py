"""
apps/worker/tasks/ping.py

Worker health check and smoke test task.
"""

from datetime import datetime, timezone
from typing import Dict, Any, Optional
from apps.worker.celery_app import celery_app
from apps.worker.resources import get_system_telemetry


@celery_app.task(name="apps.worker.tasks.ping.ping_task")
def ping_task(payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Smoke test task to verify Celery broker/worker execution and collect live telemetry.
    """
    return {
        "status": "pong",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
        "telemetry": get_system_telemetry(),
    }
