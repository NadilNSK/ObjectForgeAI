"""
apps/api/schemas/asset.py

Pydantic v2 schemas for reconstructed 3D digital assets, material maps,
LOD hierarchies, and surface-level provenance records.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class AssetResponse(BaseModel):
    id: str
    project_id: str
    job_id: Optional[str] = None
    format: str  # GLB, OBJ, PLY, BLEND, USDZ
    storage_path: str
    download_url: Optional[str] = None
    vertex_count: int
    face_count: int
    file_size_bytes: int
    lod_level: int
    is_primary: bool
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProvenanceResponse(BaseModel):
    asset_id: str
    observed_ratio: float
    ai_estimated_ratio: float
    percentage_evidence_observed: float
    percentage_ai_estimated: float
    provenance_metadata_json: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)
