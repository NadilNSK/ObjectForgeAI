"""
apps/api/schemas/reconstruction_config.py

Pydantic v2 schemas for engine profile selection, resource-aware hardware discovery,
and job estimation.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProfileInfo(BaseModel):
    name: str
    description: str
    recommended_for: str
    vram_budget_mb: int


class CapabilitiesResponse(BaseModel):
    compute_device: str
    cuda_available: bool
    vram_mb: float
    cpu_cores: int
    ram_gb: float
    supported_modes: List[str]
    profiles: List[ProfileInfo]

    model_config = ConfigDict(from_attributes=True)


class JobEstimateRequest(BaseModel):
    mode: Optional[str] = Field(default=None, description="single_image, photogrammetry, video, hybrid, optimized_asset")
    engine_mode: Optional[str] = Field(default=None, description="Alias for mode")
    profile: Optional[str] = Field(default=None, description="FAST_LOW_VRAM, BALANCED, HIGH_QUALITY, CPU_FALLBACK")
    quality_profile: Optional[str] = Field(default=None, description="Alias for profile (fast, balanced, high, ultra)")
    evidence_count: int = Field(default=1, ge=0)
    evidence_ids: Optional[List[str]] = Field(default_factory=list)


class JobEstimateResponse(BaseModel):
    mode: str
    estimated_duration_seconds: int
    estimated_seconds: Optional[int] = None
    estimated_ram_mb: int
    estimated_vram_mb: int
    estimated_vram_gb: Optional[float] = None
    recommended_profile: str
    recommended_hardware: Optional[str] = None
    consent_required: bool
    hardware_warning: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            dur = data.get("estimated_duration_seconds", 45)
            vram_mb = data.get("estimated_vram_mb", 0)
            data.setdefault("estimated_seconds", dur)
            data.setdefault("estimated_vram_gb", round(vram_mb / 1024.0, 1))
            data.setdefault("recommended_hardware", "CUDA GPU" if vram_mb > 0 else "Multi-Core CPU")
        return data
