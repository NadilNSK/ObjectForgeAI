"""
apps/api/schemas/job.py

Pydantic schemas for reconstruction jobs, lifecycle status, cancellation, retry, and SSE progress.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict, model_validator


class JobSubmitRequest(BaseModel):
    mode: Optional[str] = Field(
        default=None,
        description="Reconstruction mode: photogrammetry, video, single_image, hybrid, optimized_asset",
    )
    engine_mode: Optional[str] = Field(
        default=None,
        description="Alias for mode (e.g. single_image, photogrammetry, video, hybrid, optimize)",
    )
    profile: Optional[str] = Field(
        default="BALANCED",
        description="Execution profile: FAST_LOW_VRAM, BALANCED, HIGH_QUALITY, CPU_FALLBACK",
    )
    quality_profile: Optional[str] = Field(
        default="balanced",
        description="Alias for quality profile (fast, balanced, high, ultra)",
    )
    config: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Job configuration parameters",
    )
    evidence_ids: Optional[List[str]] = Field(
        default_factory=list,
        description="Optional list of specific evidence IDs to include in reconstruction",
    )
    parameters: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Fine-grained parameter overrides (feature matcher, mesher, UV resolution, etc.)",
    )
    consent_approximate_completion: bool = Field(
        default=False,
        description="Mandatory user consent for hybrid mode approximate AI geometry completion",
    )
    idempotency_key: Optional[str] = Field(
        default=None,
        description="Optional client token to prevent duplicate job dispatch",
    )


class JobStatusResponse(BaseModel):
    id: str
    project_id: str
    status: str  # pending, processing, completed, failed, cancelled
    mode: str
    engine_mode: Optional[str] = None
    progress_pct: float = 0.0
    progress_percent: Optional[float] = None
    current_stage: Optional[str] = None
    stage_message: Optional[str] = None
    quality_profile: Optional[str] = None
    config_json: Optional[Dict[str, Any]] = None
    telemetry_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    evidence_count: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            mode_val = data.get("mode") or data.get("engine_mode") or "photogrammetry"
            prog_val = data.get("progress_pct") if data.get("progress_pct") is not None else (data.get("progress_percent") or 0.0)
            cfg = data.get("config_json") or {}
            prof_val = cfg.get("quality_profile") or cfg.get("profile") or "balanced"
            evidence_snap = cfg.get("evidence_snapshot") or []
            data.setdefault("engine_mode", mode_val)
            data.setdefault("progress_percent", prog_val)
            data.setdefault("quality_profile", prof_val)
            data.setdefault("evidence_count", len(evidence_snap) if evidence_snap else None)
            return data

        # If data is an ORM model
        if hasattr(data, "__dict__"):
            mode_val = getattr(data, "mode", "photogrammetry")
            prog_val = getattr(data, "progress_pct", 0.0)
            cfg = getattr(data, "config_json", {}) or {}
            prof_val = cfg.get("quality_profile") or cfg.get("profile") or "balanced"
            evidence_snap = cfg.get("evidence_snapshot") or []
            
            # Create a dictionary representation for Pydantic
            res = {
                "id": str(getattr(data, "id")),
                "project_id": str(getattr(data, "project_id")),
                "status": getattr(data, "status", "pending"),
                "mode": mode_val,
                "engine_mode": mode_val,
                "progress_pct": prog_val,
                "progress_percent": prog_val,
                "current_stage": getattr(data, "current_stage", None),
                "stage_message": getattr(data, "current_stage", None),
                "quality_profile": prof_val,
                "config_json": cfg,
                "telemetry_json": getattr(data, "telemetry_json", None),
                "error_message": getattr(data, "error_message", None),
                "created_at": getattr(data, "created_at"),
                "updated_at": getattr(data, "updated_at"),
                "started_at": getattr(data, "created_at"),
                "completed_at": getattr(data, "updated_at") if getattr(data, "status", None) in ("completed", "failed", "cancelled") else None,
                "evidence_count": len(evidence_snap) if evidence_snap else None,
            }
            return res

        return data


class JobCancelResponse(BaseModel):
    job_id: str
    project_id: str
    status: str
    message: str


class JobEvent(BaseModel):
    job_id: str
    event: str  # stage_changed, progress_updated, completed, failed, cancelled
    progress_pct: float
    progress_percent: Optional[float] = None
    current_stage: str
    stage_index: Optional[int] = None
    total_stages: Optional[int] = 7
    elapsed_seconds: Optional[float] = None
    estimated_remaining_seconds: Optional[float] = None
    message: str
    timestamp: str
