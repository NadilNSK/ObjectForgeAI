"""
apps/api/schemas/vision.py

Pydantic v2 schemas for intelligent object recognition, open-vocabulary detection,
sub-component decomposition, and material characteristics.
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
