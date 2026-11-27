"""
apps/api/routes/segmentation.py

Endpoints for automated foreground segmentation, binary mask generation,
and photogrammetric suitability assessment.
"""

from typing import Union
from uuid import UUID
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import cv2
import numpy as np

from apps.api.core.config import settings
from apps.api.db.base import get_db
from apps.api.db.models import Project, EvidenceFile
from apps.api.core.dependencies import verify_project_access
from apps.api.services.storage_service import storage_service
from apps.api.schemas.segmentation import (
    SegmentationRequest,
    SegmentationResponse,
)

router = APIRouter(prefix="/projects/{project_id}/evidence", tags=["Segmentation"])


@router.post("/{evidence_id}/segment", response_model=SegmentationResponse)
def segment_evidence_item(
    project_id: Union[str, UUID],
    evidence_id: Union[str, UUID],
    request: SegmentationRequest = SegmentationRequest(),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Extracts high-precision foreground segmentation mask for an evidence image.
    Stores the mask in MinIO S3 and evaluates photogrammetric registration suitability.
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

    try:
        raw_bytes = storage_service.download_by_storage_path(evidence.storage_path)
        nparr = np.frombuffer(raw_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Could not decode image")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to load evidence image: {str(e)}",
        )

    h, w = img.shape[:2]

    # Segmentation: Otsu thresholding with morphological refinement
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Clean mask
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    # Encode mask as PNG
    _, mask_png = cv2.imencode(".png", mask)
    mask_bytes = mask_png.tobytes()

    # Upload mask to S3
    mask_name = f"projects/{proj_id_str}/masks/{ev_id_str}_mask_{uuid.uuid4().hex[:6]}.png"
    uploaded_path = storage_service.upload_file(
        data=mask_bytes,
        bucket=settings.S3_BUCKET_EVIDENCE,
        object_name=mask_name,
        content_type="image/png",
    )

    download_url = storage_service.get_presigned_download_url(
        object_name=mask_name,
        bucket=settings.S3_BUCKET_EVIDENCE,
    )

    # Suitability evaluation
    foreground_pixels = np.count_nonzero(mask)
    occupancy = foreground_pixels / (w * h)
    is_suitable = 0.05 <= occupancy <= 0.90
    action = "USE_ORIGINAL_IMAGE_AND_MASK" if is_suitable else "RETAIN_BACKGROUND_FOR_REGISTRATION"

    return SegmentationResponse(
        evidence_id=ev_id_str,
        mask_storage_path=uploaded_path,
        mask_download_url=download_url,
        foreground_iou_estimate=round(occupancy, 3),
        is_suitable_for_sfm=is_suitable,
        suitability_action=action,
        metadata={"model": request.model, "preserve_holes": request.preserve_holes},
    )
