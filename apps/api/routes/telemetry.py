"""
apps/api/routes/telemetry.py

FastAPI endpoints for physical hardware telemetry, NVML VRAM statistics,
queue worker states, and Prometheus /metrics scraping.
"""

from fastapi import APIRouter, Response
from typing import Dict, Any

from apps.api.services.hardware_telemetry import hardware_telemetry_service

router = APIRouter(tags=["Hardware & Telemetry"])


@router.get("/telemetry/hardware", response_model=Dict[str, Any])
def get_hardware_telemetry():
    """
    Returns real-time physical telemetry for CPU, host RAM, GPU VRAM (via NVML),
    GPU core temperatures, and Celery queue concurrency limits.
    """
    return hardware_telemetry_service.get_system_telemetry()


@router.get("/metrics")
def get_prometheus_metrics():
    """
    Standard Prometheus /metrics scrape endpoint.
    Exposes gauges for VRAM, CPU utilization, temperatures, and queue limits.
    """
    metrics_text = hardware_telemetry_service.format_prometheus_metrics()
    return Response(
        content=metrics_text,
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
