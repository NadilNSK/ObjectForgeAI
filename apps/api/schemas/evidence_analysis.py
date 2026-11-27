"""
apps/api/schemas/evidence_analysis.py

Pydantic v2 schemas for evidence ingestion quality analysis, multi-view readiness,
and photographic capture guidance.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class EvidenceAnalysisRequest(BaseModel):
    profile: str = Field(default="STANDARD", description="Analysis profile: QUICK, STANDARD, THOROUGH")
    detect_duplicates: bool = Field(default=True, description="Enable geometric and perceptual duplicate detection")
    generate_guidance: bool = Field(default=True, description="Generate orbital capture advice")


class EvidenceQualityItem(BaseModel):
    evidence_id: str
    filename: str
    resolution: List[int]
    sharpness_score: float
    exposure_score: float
    is_usable: bool
    rejection_reasons: List[str] = Field(default_factory=list)


class EvidenceAnalysisResponse(BaseModel):
    project_id: str
    total_files: int
    usable_files: int
    overall_readiness: str  # READY, MARGINAL, UNREADY
    overall_readiness_score: float
    average_sharpness: float
    average_exposure: float
    lighting_consistency_score: float
    duplicate_groups_count: int
    capture_guidance: List[str]
    items: List[EvidenceQualityItem]

    model_config = ConfigDict(from_attributes=True)
