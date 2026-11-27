"""
apps/api/schemas/evidence.py

Pydantic schemas for evidence file uploads, metadata extraction,
cross-image consistency analysis, and batch management.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, ConfigDict


class EvidenceItemResponse(BaseModel):
    id: str
    project_id: str
    filename: str
    file_type: str
    storage_path: str
    file_size_bytes: int
    checksum_sha256: Optional[str] = None
    checksum: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    download_url: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvidenceUploadResponse(BaseModel):
    evidence: EvidenceItemResponse
    download_url: Optional[str] = None
    message: str = "Evidence file uploaded successfully"


class BatchDeleteRequest(BaseModel):
    evidence_ids: List[str]


class BatchDeleteResponse(BaseModel):
    deleted_count: int
    deleted_ids: List[str]
    message: str


class EvidenceMetadataResponse(BaseModel):
    evidence_id: str
    project_id: str
    filename: str
    file_type: str
    file_size_bytes: int
    checksum_sha256: str
    download_url: Optional[str] = None
    metadata: Dict[str, Any]
    exif: Optional[Dict[str, Any]] = None
    camera_intrinsics: Optional[Dict[str, Any]] = None
    quality: Optional[Dict[str, Any]] = None
    user_target: Optional[Dict[str, Any]] = None


class CrossEvidenceAnalysisResponse(BaseModel):
    total_items: int
    readiness_score: float
    readiness_status: str
    duplicates: List[Dict[str, Any]]
    target_consistency: Dict[str, Any]
    overlap_analysis: Dict[str, Any]
    grouping: Dict[str, int]
    recommendations: List[str]


class MaskEditRequest(BaseModel):
    action: str = "invert"  # invert, erode, dilate, clear
    kernel_size: Optional[int] = 5


class MaskEditResponse(BaseModel):
    evidence_id: str
    mask_storage_path: str
    mask_download_url: str
    action_applied: str
    message: str = "Segmentation mask updated successfully"
