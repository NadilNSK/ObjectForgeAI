"""
apps/api/schemas/reconstruction_config.py

Pydantic v2 schemas for engine profile selection, resource-aware hardware discovery,
and job estimation.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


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
    mode: str = Field(..., description="single_image, photogrammetry, video, hybrid, optimized_asset")
    profile: str = Field(default="BALANCED")
    evidence_count: int = Field(default=1, ge=1)


class JobEstimateResponse(BaseModel):
    mode: str
    estimated_duration_seconds: int
    estimated_ram_mb: int
    estimated_vram_mb: int
    recommended_profile: str
    consent_required: bool
    hardware_warning: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
