"""
apps/api/routes/health.py

Comprehensive system health check endpoint covering PostgreSQL, Redis,
MinIO S3 storage, and worker hardware telemetry.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
import redis

from apps.api.core.config import settings
from apps.api.db.base import get_db
from apps.api.services.storage_service import storage_service
from apps.api.schemas.health import HealthCheckResponse
from apps.worker.resources import get_system_telemetry

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthCheckResponse)
def health_check(db: Session = Depends(get_db)):
    """
    Evaluates real-time operational health of all backing infrastructure services.
    """
    services_status = {}
    is_healthy = True

    # 1. Database Check
    try:
        db.execute(text("SELECT 1"))
        services_status["database"] = {"status": "healthy", "engine": "postgresql"}
    except Exception as e:
        services_status["database"] = {"status": "unhealthy", "error": str(e)}
        is_healthy = False

    # 2. Redis Check
    try:
        r = redis.from_url(settings.REDIS_URL, socket_timeout=1.5)
        r.ping()
        services_status["redis"] = {"status": "healthy"}
    except Exception as e:
        services_status["redis"] = {"status": "unhealthy", "error": str(e)}
        is_healthy = False

    # 3. Storage Check
    try:
        bucket_exists = storage_service.client.bucket_exists(settings.S3_BUCKET_EVIDENCE)
        services_status["storage"] = {
            "status": "healthy",
            "type": "minio_s3" if not storage_service.fallback_mode else "local_fallback",
            "evidence_bucket": settings.S3_BUCKET_EVIDENCE,
            "bucket_ready": bucket_exists,
        }
    except Exception as e:
        services_status["storage"] = {"status": "degraded", "error": str(e)}

    # 4. Hardware and System Telemetry
    telemetry = get_system_telemetry()

    return HealthCheckResponse(
        status="ok" if is_healthy else "degraded",
        version="0.2.0",
        services=services_status,
        system=telemetry,
    )
