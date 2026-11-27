"""
apps/api/schemas/segmentation.py

Pydantic v2 schemas for automated foreground segmentation, interactive mask prompting,
and photogrammetric suitability assessment.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class SegmentationRequest(BaseModel):
    prompt: Optional[str] = Field(None, description="Optional text prompt (e.g., 'flashlight', 'chair')")
    bbox: Optional[List[float]] = Field(None, description="Optional normalized bounding box [ymin, xmin, ymax, xmax]")
    model: str = Field(default="sam2.1-t", description="Segmentation model: sam2.1-t, fastsam-s, grabcut")
    preserve_holes: bool = Field(default=True, description="Preserve internal topological holes (handles, voids)")


class SegmentationResponse(BaseModel):
    evidence_id: str
    mask_storage_path: str
    mask_download_url: Optional[str] = None
    foreground_iou_estimate: float
    is_suitable_for_sfm: bool
    suitability_action: str  # USE_ORIGINAL_IMAGE_AND_MASK, RETAIN_BACKGROUND_FOR_REGISTRATION, etc.
    metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)
