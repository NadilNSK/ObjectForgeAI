"""
apps/api/schemas/health.py

Pydantic schema for system health checks.
"""

from typing import Dict, Any
from pydantic import BaseModel


class HealthCheckResponse(BaseModel):
    status: str
    version: str = "0.2.0"
    services: Dict[str, Any]
    system: Dict[str, Any]
