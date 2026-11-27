"""
apps/api/schemas/evidence_analysis.py

Pydantic v2 schemas for evidence ingestion quality analysis, multi-view readiness,
viewing sphere angular coverage, and photographic capture guidance.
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
    coverage_percent: float = Field(default=0.0, description="Calculated viewing sphere angular coverage")
    overlap_score: float = Field(default=0.0, description="Estimated frame-to-frame overlap score [0-100]")
    missing_views: List[str] = Field(default_factory=list, description="Specific angular blind spots detected")
    difficult_material_warnings: List[str] = Field(default_factory=list, description="Material warnings (specular, glass, etc.)")
    scale_calibration_guidance: List[str] = Field(default_factory=list, description="Guidance on placing metric scale markers")

    model_config = ConfigDict(from_attributes=True)


class CoverageSector(BaseModel):
    name: str
    angle_min_deg: float
    angle_max_deg: float
    count: int
    status: str  # ADEQUATE, SPARSE, MISSING


class CoverageReportResponse(BaseModel):
    project_id: str
    total_files: int
    usable_files: int
    coverage_percent: float
    elevation_rings: Dict[str, Any]
    azimuth_sectors: List[CoverageSector]
    detected_gaps: List[str]
    recommended_next_views: List[str]

    model_config = ConfigDict(from_attributes=True)


class CaptureGuidanceResponse(BaseModel):
    profile: str  # QUICK, STANDARD, PROFESSIONAL
    profile_label: str
    target_object_label: str
    detected_category: str
    min_photos: int
    max_photos: int
    elevation_rings: int
    material_advice: List[str]
    lighting_instructions: List[str]
    scale_calibration_instructions: List[str]
    difficult_material_warnings: List[str]
    sequential_steps: List[str]

    model_config = ConfigDict(from_attributes=True)
