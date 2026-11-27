"""
apps/api/routes/assets.py

Endpoints for 3D asset cataloging, authorized binary file downloads,
LOD selection, and geometric provenance inspection.
"""

from typing import List, Union
from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, RedirectResponse
from sqlalchemy.orm import Session

from apps.api.core.config import settings
from apps.api.db.base import get_db
from apps.api.db.models import Project, Asset, ProvenanceRecord
from apps.api.core.dependencies import verify_project_access
from apps.api.services.storage_service import storage_service
from apps.api.schemas.asset import (
    AssetResponse,
    ProvenanceResponse,
)

router = APIRouter(prefix="/projects/{project_id}/assets", tags=["3D Assets & Provenance"])


@router.get("", response_model=List[AssetResponse])
def list_project_assets(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    List all reconstructed and optimized 3D digital assets for this project.
    Access is strictly isolated to the project owner.
    """
    proj_id_str = str(project_id)
    assets = (
        db.query(Asset)
        .filter(Asset.project_id == proj_id_str)
        .order_by(Asset.created_at.desc())
        .all()
    )

    results = []
    for a in assets:
        download_url = storage_service.generate_presigned_download_url(
            bucket=settings.S3_BUCKET_ARTIFACTS,
            object_name=a.storage_path.replace(f"s3://{settings.S3_BUCKET_ARTIFACTS}/", ""),
        )
        results.append(
            AssetResponse(
                id=str(a.id),
                project_id=str(a.project_id),
                job_id=str(a.job_id) if a.job_id else None,
                format=a.format,
                storage_path=a.storage_path,
                download_url=download_url,
                vertex_count=a.vertex_count,
                face_count=a.face_count,
                file_size_bytes=a.file_size_bytes,
                lod_level=a.lod_level,
                is_primary=a.is_primary,
                metadata_json=a.metadata_json,
                created_at=a.created_at,
            )
        )
    return results


@router.get("/{asset_id}", response_model=AssetResponse)
def get_asset(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Retrieve asset metadata, mesh statistics, and direct download links.
    """
    proj_id_str = str(project_id)
    ast_id_str = str(asset_id)

    asset = (
        db.query(Asset)
        .filter(Asset.id == ast_id_str, Asset.project_id == proj_id_str)
        .first()
    )
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{ast_id_str}' not found in project",
        )

    download_url = storage_service.generate_presigned_download_url(
        bucket=settings.S3_BUCKET_ARTIFACTS,
        object_name=asset.storage_path.replace(f"s3://{settings.S3_BUCKET_ARTIFACTS}/", ""),
    )

    return AssetResponse(
        id=str(asset.id),
        project_id=str(asset.project_id),
        job_id=str(asset.job_id) if asset.job_id else None,
        format=asset.format,
        storage_path=asset.storage_path,
        download_url=download_url,
        vertex_count=asset.vertex_count,
        face_count=asset.face_count,
        file_size_bytes=asset.file_size_bytes,
        lod_level=asset.lod_level,
        is_primary=asset.is_primary,
        metadata_json=asset.metadata_json,
        created_at=asset.created_at,
    )


@router.get("/{asset_id}/download")
def download_asset_file(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    format: str = Query(default="glb", description="Desired format: glb, obj, blend, ply"),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Authorized binary download endpoint.
    Verifies user ownership and streams the 3D asset file with proper MIME type.
    """
    proj_id_str = str(project_id)
    ast_id_str = str(asset_id)

    asset = (
        db.query(Asset)
        .filter(Asset.id == ast_id_str, Asset.project_id == proj_id_str)
        .first()
    )
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{ast_id_str}' not found in project",
        )

    try:
        data = storage_service.download_by_storage_path(asset.storage_path)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve 3D asset from storage: {str(e)}",
        )

    content_types = {
        "glb": "model/gltf-binary",
        "gltf": "model/gltf+json",
        "obj": "text/plain",
        "blend": "application/x-blender",
        "ply": "application/octet-stream",
    }
    media_type = content_types.get(asset.format.lower(), "application/octet-stream")
    filename = Path(asset.storage_path).name or f"asset_{asset.id}.{asset.format.lower()}"

    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{asset_id}/provenance", response_model=ProvenanceResponse)
def get_asset_provenance(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Returns strict surface-level provenance attribution, distinguishing observed
    photogrammetric geometry from AI-estimated geometry.
    Adheres strictly to AGENTS.md Rule 4.
    """
    proj_id_str = str(project_id)
    ast_id_str = str(asset_id)

    asset = (
        db.query(Asset)
        .filter(Asset.id == ast_id_str, Asset.project_id == proj_id_str)
        .first()
    )
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{ast_id_str}' not found in project",
        )

    provenance = (
        db.query(ProvenanceRecord)
        .filter(ProvenanceRecord.asset_id == ast_id_str)
        .first()
    )

    if not provenance:
        # Default 100% observed if not hybrid
        return ProvenanceResponse(
            asset_id=ast_id_str,
            observed_ratio=1.0,
            ai_estimated_ratio=0.0,
            percentage_evidence_observed=100.0,
            percentage_ai_estimated=0.0,
            provenance_metadata_json={"source": "direct_photogrammetric_reconstruction"},
        )

    obs = provenance.observed_ratio
    est = provenance.ai_estimated_ratio

    return ProvenanceResponse(
        asset_id=ast_id_str,
        observed_ratio=obs,
        ai_estimated_ratio=est,
        percentage_evidence_observed=round(obs * 100.0, 2),
        percentage_ai_estimated=round(est * 100.0, 2),
        provenance_metadata_json=provenance.provenance_metadata_json or {},
    )
