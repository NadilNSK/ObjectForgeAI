"""
apps/api/routes/evidence.py

Evidence file management endpoints for uploading, cataloging, inspecting,
and organizing photographs, live keyframes, and turntable videos.
Integrates MinIO S3 object storage with PostgreSQL metadata indexing,
genuine EXIF/camera intrinsics extraction, cross-evidence consistency analysis,
batch deletion, and editable segmentation masks.
"""

import hashlib
import uuid
from typing import List, Union, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
import cv2
import numpy as np

from apps.api.core.config import settings
from apps.api.db.base import get_db
from apps.api.db.models import Project, EvidenceFile
from apps.api.core.dependencies import verify_project_access
from apps.api.services.storage_service import storage_service
from apps.api.services.metadata_service import metadata_service
from apps.api.schemas.evidence import (
    EvidenceItemResponse,
    EvidenceUploadResponse,
    BatchDeleteRequest,
    BatchDeleteResponse,
    EvidenceMetadataResponse,
    CrossEvidenceAnalysisResponse,
    MaskEditRequest,
    MaskEditResponse,
)

router = APIRouter(prefix="/projects/{project_id}/evidence", tags=["Evidence"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_IMAGE_SIZE = 500 * 1024 * 1024
MAX_VIDEO_SIZE = 2 * 1024 * 1024 * 1024


def _delete_storage_path(storage_path: Optional[str], default_bucket: str = settings.S3_BUCKET_EVIDENCE) -> None:
    """Helper to remove an object from MinIO or fallback storage."""
    if not storage_path:
        return
    try:
        if storage_path.startswith("s3://"):
            parts = storage_path[5:].split("/", 1)
            bucket = parts[0]
            name = parts[1] if len(parts) > 1 else ""
            storage_service.delete_file(bucket=bucket, object_name=name)
        else:
            storage_service.delete_file(bucket=default_bucket, object_name=storage_path)
    except Exception:
        pass


@router.post("", response_model=EvidenceUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    project_id: Union[str, UUID],
    file: UploadFile = File(...),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Upload an evidence file (photo, multi-view frame, or video) to MinIO S3,
    extract genuine EXIF tags, camera intrinsics, and quality diagnostics,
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
            detail="Image size exceeds maximum limit of 500 MB",
        )
    elif content_type.startswith("video/") and file_size > MAX_VIDEO_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Video size exceeds maximum limit of 2 GB",
        )

    sha256_hash = hashlib.sha256(file_bytes).hexdigest()

    # Determine file type
    if content_type.startswith("image/"):
        file_type = "image"
        extracted_meta = metadata_service.extract_image_metadata(file_bytes, filename)
    elif content_type.startswith("video/"):
        file_type = "video"
        extracted_meta = metadata_service.extract_video_metadata(file_bytes, filename)
    else:
        file_type = "raw"
        extracted_meta = {"format": file_ext.lstrip("."), "is_video": False}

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

    combined_meta = {
        "content_type": content_type,
        "original_filename": file.filename,
        **extracted_meta,
    }

    # Record in database
    evidence = EvidenceFile(
        id=evidence_uuid,
        project_id=proj_id_str,
        filename=filename,
        file_type=file_type,
        storage_path=uploaded_path,
        file_size_bytes=file_size,
        checksum_sha256=sha256_hash,
        metadata_json=combined_meta,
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
        "download_url": download_url,
        "created_at": evidence.created_at,
    }

    return EvidenceUploadResponse(
        evidence=EvidenceItemResponse.model_validate(item_dict),
        download_url=download_url,
        message="Evidence file uploaded successfully",
    )


@router.post("/batch", response_model=List[EvidenceItemResponse], status_code=status.HTTP_201_CREATED)
async def upload_evidence_batch(
    project_id: Union[str, UUID],
    files: List[UploadFile] = File(...),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Batch upload multiple photographs, video chunks, or live-captured keyframes.
    Extracts metadata for each file and returns cataloged evidence items.
    """
    proj_id_str = str(project_id)
    uploaded_items = []

    for file in files:
        filename = file.filename or "keyframe.jpg"
        file_ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if file_ext not in ALLOWED_EXTENSIONS:
            continue

        file_bytes = await file.read()
        if len(file_bytes) == 0:
            continue

        content_type = file.content_type or ("image/jpeg" if file_ext in {".jpg", ".jpeg", ".png", ".webp"} else "video/mp4")
        if content_type.startswith("image/"):
            file_type = "image"
            extracted_meta = metadata_service.extract_image_metadata(file_bytes, filename)
        else:
            file_type = "video"
            extracted_meta = metadata_service.extract_video_metadata(file_bytes, filename)

        sha256_hash = hashlib.sha256(file_bytes).hexdigest()
        evidence_uuid = str(uuid.uuid4())
        storage_path = f"projects/{proj_id_str}/evidence/{evidence_uuid}_{filename}"

        await file.seek(0)
        storage_service.upload_file(
            file_data=file.file,
            object_name=storage_path,
            bucket=settings.S3_BUCKET_EVIDENCE,
            content_type=content_type,
        )

        combined_meta = {
            "source": "live_camera_capture",
            "content_type": content_type,
            "original_filename": file.filename,
            "is_valid_evidence": True,
            **extracted_meta,
        }

        evidence = EvidenceFile(
            id=evidence_uuid,
            project_id=proj_id_str,
            filename=filename,
            file_type=file_type,
            storage_path=storage_path,
            file_size_bytes=len(file_bytes),
            checksum_sha256=sha256_hash,
            metadata_json=combined_meta,
        )
        db.add(evidence)
        db.commit()
        db.refresh(evidence)

        download_url = storage_service.get_presigned_download_url(
            object_name=storage_path,
            bucket=settings.S3_BUCKET_EVIDENCE,
        )

        uploaded_items.append(
            EvidenceItemResponse(
                id=str(evidence.id),
                project_id=str(evidence.project_id),
                filename=evidence.filename,
                file_type=evidence.file_type,
                storage_path=evidence.storage_path,
                file_size_bytes=evidence.file_size_bytes,
                checksum_sha256=evidence.checksum_sha256,
                checksum=evidence.checksum_sha256,
                metadata_json=evidence.metadata_json,
                download_url=download_url,
                created_at=evidence.created_at,
            )
        )

    return uploaded_items


@router.get("", response_model=List[EvidenceItemResponse])
def list_evidence(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    List all evidence files uploaded for this project with presigned download URLs.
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
        download_url = storage_service.get_presigned_download_url(
            object_name=item.storage_path,
            bucket=settings.S3_BUCKET_EVIDENCE,
        )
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
                download_url=download_url,
                created_at=item.created_at,
            )
        )
    return results


@router.get("/consistency", response_model=CrossEvidenceAnalysisResponse)
def get_cross_evidence_consistency(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Analyze cross-image target category consistency, sequential visual overlap,
    perceptual duplicates (dHash Hamming distance <= 4), and overall 0-100% reconstruction readiness.
    """
    proj_id_str = str(project_id)
    evidence_items = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .order_by(EvidenceFile.created_at.asc())
        .all()
    )

    items_dicts = []
    for item in evidence_items:
        items_dicts.append({
            "id": str(item.id),
            "filename": item.filename,
            "file_type": item.file_type,
            "metadata_json": item.metadata_json or {},
        })

    analysis = metadata_service.analyze_cross_evidence(items_dicts)
    return CrossEvidenceAnalysisResponse(**analysis)


@router.post("/batch-delete", response_model=BatchDeleteResponse)
def batch_delete_evidence(
    project_id: Union[str, UUID],
    delete_req: BatchDeleteRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Batch delete multiple evidence files from PostgreSQL and MinIO S3.
    """
    proj_id_str = str(project_id)
    if not delete_req.evidence_ids:
        return BatchDeleteResponse(
            deleted_count=0,
            deleted_ids=[],
            message="No evidence IDs provided for deletion",
        )

    evidence_items = (
        db.query(EvidenceFile)
        .filter(
            EvidenceFile.project_id == proj_id_str,
            EvidenceFile.id.in_(delete_req.evidence_ids),
        )
        .all()
    )

    deleted_ids = []
    for item in evidence_items:
        # Clean up storage
        _delete_storage_path(item.storage_path)
        # Also clean up mask if present
        if item.metadata_json and isinstance(item.metadata_json, dict):
            mask_path = item.metadata_json.get("segmentation_mask_path")
            if mask_path:
                _delete_storage_path(mask_path)

        deleted_ids.append(str(item.id))
        db.delete(item)

    db.commit()

    return BatchDeleteResponse(
        deleted_count=len(deleted_ids),
        deleted_ids=deleted_ids,
        message=f"Successfully deleted {len(deleted_ids)} evidence file(s)",
    )


@router.get("/{evidence_id}", response_model=EvidenceItemResponse)
def get_evidence_item(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Get a single evidence item with its download URL and metadata.
    """
    proj_id_str = str(project_id)
    ev_id_str = str(evidence_id)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == ev_id_str, EvidenceFile.project_id == proj_id_str)
        .first()
    )
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file '{ev_id_str}' not found in project",
        )

    download_url = storage_service.get_presigned_download_url(
        object_name=evidence.storage_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )

    return EvidenceItemResponse(
        id=str(evidence.id),
        project_id=str(evidence.project_id),
        filename=evidence.filename,
        file_type=evidence.file_type,
        storage_path=evidence.storage_path,
        file_size_bytes=evidence.file_size_bytes,
        checksum_sha256=evidence.checksum_sha256,
        checksum=evidence.checksum_sha256,
        metadata_json=evidence.metadata_json,
        download_url=download_url,
        created_at=evidence.created_at,
    )


@router.get("/{evidence_id}/metadata", response_model=EvidenceMetadataResponse)
def get_evidence_metadata(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Detailed inspection metadata for a single evidence item:
    genuine EXIF tags, camera intrinsics, photometric diagnostics,
    dHash, user target overrides, and retake recommendations.
    """
    proj_id_str = str(project_id)
    ev_id_str = str(evidence_id)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == ev_id_str, EvidenceFile.project_id == proj_id_str)
        .first()
    )
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file '{ev_id_str}' not found in project",
        )

    meta = dict(evidence.metadata_json or {})

    # If metadata wasn't extracted during upload (e.g. legacy test item), extract dynamically
    if "quality" not in meta and "width" not in meta:
        try:
            raw_bytes = storage_service.download_by_storage_path(evidence.storage_path)
            if evidence.file_type == "video":
                fresh_meta = metadata_service.extract_video_metadata(raw_bytes, evidence.filename)
            else:
                fresh_meta = metadata_service.extract_image_metadata(raw_bytes, evidence.filename)
            meta.update(fresh_meta)
            evidence.metadata_json = meta
            db.commit()
            db.refresh(evidence)
        except Exception:
            pass

    download_url = storage_service.get_presigned_download_url(
        object_name=evidence.storage_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )

    return EvidenceMetadataResponse(
        evidence_id=str(evidence.id),
        project_id=str(evidence.project_id),
        filename=evidence.filename,
        file_type=evidence.file_type,
        file_size_bytes=evidence.file_size_bytes,
        checksum_sha256=evidence.checksum_sha256,
        download_url=download_url,
        metadata=meta,
        exif=meta.get("exif"),
        camera_intrinsics=meta.get("camera_intrinsics"),
        quality=meta.get("quality"),
        user_target=meta.get("user_target"),
    )


@router.get("/{evidence_id}/download")
def get_evidence_download_url(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Returns presigned download URL for direct asset retrieval.
    """
    proj_id_str = str(project_id)
    ev_id_str = str(evidence_id)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == ev_id_str, EvidenceFile.project_id == proj_id_str)
        .first()
    )
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file '{ev_id_str}' not found in project",
        )

    download_url = storage_service.get_presigned_download_url(
        object_name=evidence.storage_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )
    return {"evidence_id": ev_id_str, "download_url": download_url}


@router.delete("/{evidence_id}", status_code=status.HTTP_200_OK)
def delete_evidence_item(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Delete a single evidence file from PostgreSQL and MinIO S3.
    """
    proj_id_str = str(project_id)
    ev_id_str = str(evidence_id)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == ev_id_str, EvidenceFile.project_id == proj_id_str)
        .first()
    )
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file '{ev_id_str}' not found in project",
        )

    _delete_storage_path(evidence.storage_path)
    if evidence.metadata_json and isinstance(evidence.metadata_json, dict):
        mask_path = evidence.metadata_json.get("segmentation_mask_path")
        if mask_path:
            _delete_storage_path(mask_path)

    db.delete(evidence)
    db.commit()

    return {"message": f"Evidence file '{ev_id_str}' successfully deleted", "evidence_id": ev_id_str}


@router.post("/{evidence_id}/mask/edit", response_model=MaskEditResponse)
def edit_evidence_mask(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    request: MaskEditRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Edit the segmentation mask for an evidence image:
    actions: 'invert' (bitwise NOT), 'erode' (shrink boundary),
    'dilate' (expand boundary), 'clear' (reset to zero).
    Preserves original raw evidence file and updates the mask in MinIO.
    """
    proj_id_str = str(project_id)
    ev_id_str = str(evidence_id)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == ev_id_str, EvidenceFile.project_id == proj_id_str)
        .first()
    )
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file '{ev_id_str}' not found in project",
        )

    meta = dict(evidence.metadata_json or {})
    mask_storage_path = meta.get("segmentation_mask_path")

    # Load existing mask or generate initial threshold mask from evidence image
    mask_img: Optional[np.ndarray] = None
    if mask_storage_path:
        try:
            mask_bytes = storage_service.download_by_storage_path(mask_storage_path)
            nparr = np.frombuffer(mask_bytes, np.uint8)
            mask_img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
        except Exception:
            mask_img = None

    if mask_img is None:
        # Generate baseline mask from evidence
        try:
            raw_bytes = storage_service.download_by_storage_path(evidence.storage_path)
            nparr = np.frombuffer(raw_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is not None:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                _, mask_img = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            else:
                mask_img = np.zeros((512, 512), dtype=np.uint8)
        except Exception:
            mask_img = np.zeros((512, 512), dtype=np.uint8)

    # Apply requested transformation
    action = request.action.lower()
    k_size = request.kernel_size or 5
    if k_size % 2 == 0:
        k_size += 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))

    if action == "invert":
        mask_img = cv2.bitwise_not(mask_img)
    elif action == "erode":
        mask_img = cv2.erode(mask_img, kernel, iterations=1)
    elif action == "dilate":
        mask_img = cv2.dilate(mask_img, kernel, iterations=1)
    elif action == "clear":
        mask_img = np.zeros_like(mask_img)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported mask action '{action}'. Supported: invert, erode, dilate, clear",
        )

    # Encode updated mask to PNG
    _, mask_png = cv2.imencode(".png", mask_img)
    edited_mask_bytes = mask_png.tobytes()

    # Save to MinIO
    new_mask_path = f"projects/{proj_id_str}/masks/{ev_id_str}_mask_edited_{uuid.uuid4().hex[:6]}.png"
    uploaded_path = storage_service.upload_file(
        data=edited_mask_bytes,
        bucket=settings.S3_BUCKET_EVIDENCE,
        object_name=new_mask_path,
        content_type="image/png",
    )

    download_url = storage_service.get_presigned_download_url(
        object_name=new_mask_path,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )

    # Update metadata
    meta["segmentation_mask_path"] = uploaded_path
    meta["mask_edited"] = True
    meta["last_mask_action"] = action
    evidence.metadata_json = meta
    db.commit()
    db.refresh(evidence)

    return MaskEditResponse(
        evidence_id=ev_id_str,
        mask_storage_path=uploaded_path,
        mask_download_url=download_url,
        action_applied=action,
        message=f"Mask successfully updated with '{action}' action",
    )
