"""
apps/api/schemas/job.py

Pydantic schemas for reconstruction jobs, lifecycle status, cancellation, and SSE progress.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class JobSubmitRequest(BaseModel):
    mode: str = Field(default="hybrid", description="Reconstruction mode: photogrammetry, video, single_image, hybrid, optimized_asset")
    config: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Job configuration parameters")
    consent_approximate_completion: bool = Field(
        default=False,
        description="Mandatory user consent for hybrid mode approximate AI geometry completion",
    )


class JobStatusResponse(BaseModel):
    id: str
    project_id: str
    status: str  # pending, processing, completed, failed, cancelled
    mode: str
    progress_pct: float
    current_stage: Optional[str] = None
    config_json: Optional[Dict[str, Any]] = None
    telemetry_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobCancelResponse(BaseModel):
    job_id: str
    project_id: str
    status: str
    message: str


class JobEvent(BaseModel):
    job_id: str
    event: str  # stage_changed, progress_updated, completed, failed, cancelled
    progress_pct: float
    current_stage: str
    message: str
    timestamp: str
