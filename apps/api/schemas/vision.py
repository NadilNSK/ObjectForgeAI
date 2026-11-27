"""
apps/api/schemas/vision.py

Pydantic v2 schemas for intelligent object recognition, open-vocabulary detection,
sub-component decomposition, target review and manual correction.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class DetectionBox(BaseModel):
    label: str
    confidence: float
    bbox: List[float] = Field(..., description="Normalized bounding box [ymin, xmin, ymax, xmax]")
    attributes: Dict[str, Any] = Field(default_factory=dict)


class ComponentItem(BaseModel):
    name: str
    confidence: float
    bbox: List[float]


class ObjectRecognitionResponse(BaseModel):
    evidence_id: str
    detections: List[DetectionBox]
    primary_target: Optional[DetectionBox] = None
    components: List[ComponentItem] = Field(default_factory=list)
    dominant_colors: List[str] = Field(default_factory=list)
    estimated_materials: Dict[str, float] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class TargetUpdateRequest(BaseModel):
    """Payload for user review and manual correction of detected target object."""
    label: str = Field(..., min_length=1, description="Corrected or confirmed object label")
    category: Optional[str] = Field(default="UNKNOWN", description="User-selected semantic category")
    bbox: Optional[List[float]] = Field(default=None, description="Optional adjusted normalized bounding box [ymin, xmin, ymax, xmax]")
    notes: Optional[str] = Field(default=None, description="Optional user notes or material hints")
