"""
apps/api/schemas/evidence.py

Pydantic schemas for evidence file uploads and metadata.
"""

from datetime import datetime
from typing import Optional, Dict, Any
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
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvidenceUploadResponse(BaseModel):
    evidence: EvidenceItemResponse
    download_url: Optional[str] = None
    message: str = "Evidence file uploaded successfully"
