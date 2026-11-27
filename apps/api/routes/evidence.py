"""
apps/api/routes/evidence.py

Evidence file management endpoints for uploading and cataloging photos and videos.
Integrates MinIO S3 object storage with PostgreSQL metadata indexing.
"""

import hashlib
import uuid
from typing import List, Union
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from apps.api.core.config import settings
from apps.api.db.base import get_db
from apps.api.db.models import Project, EvidenceFile
from apps.api.core.dependencies import verify_project_access
from apps.api.services.storage_service import storage_service
from apps.api.schemas.evidence import EvidenceItemResponse, EvidenceUploadResponse

router = APIRouter(prefix="/projects/{project_id}/evidence", tags=["Evidence"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".mp4", ".mov", ".avi", ".mkv"}
MAX_IMAGE_SIZE = 500 * 1024 * 1024
MAX_VIDEO_SIZE = 2 * 1024 * 1024 * 1024


@router.post("", response_model=EvidenceUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    project_id: Union[str, UUID],
    file: UploadFile = File(...),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Upload an evidence file (photo, multi-view frame, or video) to MinIO S3
    and record its cryptographic checksum and metadata.
    """
    proj_id_str = str(project_id)
    filename = file.filename or "evidence_file"

    # Extension validation
    file_ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file_ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    file_bytes = await file.read()
    file_size = len(file_bytes)
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes)",
        )

    # Size validation
    content_type = file.content_type or "application/octet-stream"
    if content_type.startswith("image/") and file_size > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image size exceeds maximum limit of 500 MB",
        )
    elif content_type.startswith("video/") and file_size > MAX_VIDEO_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Video size exceeds maximum limit of 2 GB",
        )

    sha256_hash = hashlib.sha256(file_bytes).hexdigest()

    # Determine file type
    content_type = file.content_type or "application/octet-stream"
    if content_type.startswith("image/"):
        file_type = "image"
    elif content_type.startswith("video/"):
        file_type = "video"
    else:
        file_type = "raw"

    # Generate unique storage path
    evidence_uuid = str(uuid.uuid4())
    filename = file.filename or f"evidence_{evidence_uuid}"
    storage_path = f"projects/{proj_id_str}/evidence/{evidence_uuid}_{filename}"

    # Reset file pointer and upload
    await file.seek(0)
    uploaded_path = storage_service.upload_file(
        file_data=file.file,
        object_name=storage_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
        content_type=content_type,
    )

    # Record in database
    evidence = EvidenceFile(
        id=evidence_uuid,
        project_id=proj_id_str,
        filename=filename,
        file_type=file_type,
        storage_path=uploaded_path,
        file_size_bytes=file_size,
        checksum_sha256=sha256_hash,
        metadata_json={
            "content_type": content_type,
            "original_filename": file.filename,
        },
    )
    db.add(evidence)
    db.commit()
    db.refresh(evidence)

    download_url = storage_service.get_presigned_download_url(
        object_name=storage_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )

    item_dict = {
        "id": str(evidence.id),
        "project_id": str(evidence.project_id),
        "filename": evidence.filename,
        "file_type": evidence.file_type,
        "storage_path": evidence.storage_path,
        "file_size_bytes": evidence.file_size_bytes,
        "checksum_sha256": evidence.checksum_sha256,
        "checksum": evidence.checksum_sha256,
        "metadata_json": evidence.metadata_json,
        "created_at": evidence.created_at,
    }

    return EvidenceUploadResponse(
        evidence=EvidenceItemResponse.model_validate(item_dict),
        download_url=download_url,
        message="Evidence file uploaded successfully",
    )


@router.get("", response_model=List[EvidenceItemResponse])
def list_evidence(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    List all evidence files uploaded for this project.
    """
    proj_id_str = str(project_id)
    evidence_items = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .order_by(EvidenceFile.created_at.desc())
        .all()
    )
    results = []
    for item in evidence_items:
        results.append(
            EvidenceItemResponse(
                id=str(item.id),
                project_id=str(item.project_id),
                filename=item.filename,
                file_type=item.file_type,
                storage_path=item.storage_path,
                file_size_bytes=item.file_size_bytes,
                checksum_sha256=item.checksum_sha256,
                checksum=item.checksum_sha256,
                metadata_json=item.metadata_json,
                created_at=item.created_at,
            )
        )
    return results
