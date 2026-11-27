"""
apps/api/routes/exports.py

API routes for 3D asset packaging, multi-format conversion, PBR ORM baking,
LOD bundling, and download of engine-ready zip archives.
"""

import io
from pathlib import Path
from typing import List, Union, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from apps.api.core.config import settings
from apps.api.core.dependencies import verify_project_access
from apps.api.db.base import get_db
from apps.api.db.models import Project, Asset, ProvenanceRecord
from apps.api.schemas.export import (
    AssetExportRequest,
    AssetExportResponse,
    ExportPreset,
)
from apps.api.services.exporter_service import exporter_service
from apps.api.services.storage_service import storage_service
from apps.api.routes.assets import _load_trimesh_from_asset

router = APIRouter(
    prefix="/projects/{project_id}/assets/{asset_id}/exports",
    tags=["Asset Exports & Integrations"],
)


@router.get("/presets", response_model=Dict[str, Any])
def get_export_presets():
    """
    Returns available destination presets (Blender, Unreal Engine, Unity, 3D Printing, Web LOD, ARKit)
    with their optimal coordinate spaces, unit scales, formats, and material configurations.
    """
    return {
        "presets": {
            preset.value: exporter_service.PRESET_DEFAULTS.get(preset, {})
            for preset in ExportPreset
            if preset != ExportPreset.CUSTOM
        },
        "supported_formats": ["glb", "gltf", "obj", "fbx", "blend", "stl", "ply", "usdz"],
        "unit_scales": ["meters", "centimeters", "millimeters", "inches"],
        "coordinate_conventions": ["y_up", "z_up"],
    }


@router.post("", response_model=AssetExportResponse, status_code=status.HTTP_201_CREATED)
def create_asset_export_package(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    request: AssetExportRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Generates a production-grade asset bundle packaged with models, PBR textures,
    ORM maps, discrete LODs, manifest, and evidentiary provenance.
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

    # 1. Load active geometry (honoring non-destructive revisions)
    mesh = _load_trimesh_from_asset(asset)

    # 2. Retrieve provenance record (AGENTS.md Rule 4)
    prov = db.query(ProvenanceRecord).filter(ProvenanceRecord.asset_id == ast_id_str).first()
    meta = dict(asset.metadata_json or {})
    manual_ratio = float(meta.get("manually_edited_ratio", 0.0))

    if prov:
        prov_dict = {
            "asset_id": ast_id_str,
            "observed_ratio": prov.observed_ratio,
            "ai_estimated_ratio": prov.ai_estimated_ratio,
            "manually_edited_ratio": manual_ratio,
            "percentage_evidence_observed": round(prov.observed_ratio * 100.0, 2),
            "percentage_ai_estimated": round(prov.ai_estimated_ratio * 100.0, 2),
            "percentage_manually_edited": round(manual_ratio * 100.0, 2),
            "provenance_notes": "ObjectForge AI strict evidentiary provenance audit.",
        }
    else:
        obs = max(0.0, 1.0 - manual_ratio)
        prov_dict = {
            "asset_id": ast_id_str,
            "observed_ratio": obs,
            "ai_estimated_ratio": 0.0,
            "manually_edited_ratio": manual_ratio,
            "percentage_evidence_observed": round(obs * 100.0, 2),
            "percentage_ai_estimated": 0.0,
            "percentage_manually_edited": round(manual_ratio * 100.0, 2),
            "provenance_notes": "Direct photogrammetric reconstruction evidence.",
        }

    # 3. Generate export bundle
    asset_name = f"object_{ast_id_str[:8]}"
    try:
        zip_path, manifest = exporter_service.export_asset_package(
            mesh=mesh,
            request=request,
            asset_id=ast_id_str,
            project_id=proj_id_str,
            asset_name=asset_name,
            provenance_data=prov_dict,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Export generation failed: {str(e)}",
        )

    # 4. Upload zip bundle to persistent artifact storage
    zip_bytes = zip_path.read_bytes()
    zip_name = zip_path.name
    s3_obj_name = f"exports/{ast_id_str}/{zip_name}"

    storage_path = storage_service.upload_file(
        data=zip_bytes,
        bucket=settings.S3_BUCKET_ARTIFACTS,
        object_name=s3_obj_name,
        content_type="application/zip",
    )

    download_url = storage_service.generate_presigned_download_url(
        bucket=settings.S3_BUCKET_ARTIFACTS,
        object_name=s3_obj_name,
    )

    # 5. Persist export history into asset metadata
    exports_list = list(meta.get("exports", []))
    export_entry = {
        "export_id": manifest["export_id"],
        "preset": manifest["preset"],
        "formats": manifest["formats"],
        "package_filename": zip_name,
        "storage_path": storage_path,
        "file_size_bytes": len(zip_bytes),
        "manifest": manifest,
        "created_at": manifest["created_at"],
    }
    exports_list.append(export_entry)
    meta["exports"] = exports_list
    asset.metadata_json = meta
    db.commit()
    db.refresh(asset)

    # Clean up local temp zip
    try:
        zip_path.unlink(missing_ok=True)
    except Exception:
        pass

    return AssetExportResponse(
        export_id=manifest["export_id"],
        asset_id=ast_id_str,
        project_id=proj_id_str,
        package_filename=zip_name,
        file_size_bytes=len(zip_bytes),
        download_url=download_url,
        formats=manifest["formats"],
        preset=manifest["preset"],
        manifest=manifest,
        created_at=manifest["created_at"],
    )


@router.get("", response_model=List[AssetExportResponse])
def list_asset_exports(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    List all previously generated export packages for this asset.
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

    meta = dict(asset.metadata_json or {})
    raw_exports = meta.get("exports", [])

    results = []
    for exp in raw_exports:
        s3_obj = exp.get("storage_path", "").replace(f"s3://{settings.S3_BUCKET_ARTIFACTS}/", "")
        download_url = storage_service.generate_presigned_download_url(
            bucket=settings.S3_BUCKET_ARTIFACTS,
            object_name=s3_obj,
        )
        results.append(
            AssetExportResponse(
                export_id=exp["export_id"],
                asset_id=ast_id_str,
                project_id=proj_id_str,
                package_filename=exp["package_filename"],
                file_size_bytes=exp["file_size_bytes"],
                download_url=download_url,
                formats=exp["formats"],
                preset=exp["preset"],
                manifest=exp.get("manifest", {}),
                created_at=exp["created_at"],
            )
        )
    return results


@router.get("/{export_id}/download")
def download_export_package(
    project_id: Union[str, UUID],
    asset_id: Union[str, UUID],
    export_id: str,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Streams the binary zip package directly to client.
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

    meta = dict(asset.metadata_json or {})
    raw_exports = meta.get("exports", [])
    target_exp = next((e for e in raw_exports if e["export_id"] == export_id), None)

    if not target_exp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Export package '{export_id}' not found",
        )

    try:
        data = storage_service.download_by_storage_path(target_exp["storage_path"])
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve export archive: {str(e)}",
        )

    filename = target_exp.get("package_filename", f"export_{export_id}.zip")

    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
