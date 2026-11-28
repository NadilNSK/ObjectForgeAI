"""
apps/api/schemas/asset.py

Pydantic v2 schemas for reconstructed 3D digital assets, material maps,
revisions, geometry editing, mesh diagnostics, and surface-level provenance records.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    manually_edited_ratio: float = 0.0
    percentage_evidence_observed: float
    percentage_ai_estimated: float
    percentage_manually_edited: float = 0.0
    provenance_metadata_json: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_manual_edits(cls, data: Any) -> Any:
        if isinstance(data, dict):
            manual = data.get("manually_edited_ratio", 0.0)
            data.setdefault("percentage_manually_edited", round(manual * 100.0, 2))
        elif hasattr(data, "__dict__"):
            meta = getattr(data, "provenance_metadata_json", {}) or {}
            manual = meta.get("manually_edited_ratio", 0.0)
            obs = getattr(data, "observed_ratio", 1.0)
            est = getattr(data, "ai_estimated_ratio", 0.0)
            return {
                "asset_id": str(getattr(data, "asset_id")),
                "observed_ratio": obs,
                "ai_estimated_ratio": est,
                "manually_edited_ratio": manual,
                "percentage_evidence_observed": round(obs * 100.0, 2),
                "percentage_ai_estimated": round(est * 100.0, 2),
                "percentage_manually_edited": round(manual * 100.0, 2),
                "provenance_metadata_json": meta,
            }
        return data


class AssetRevisionRequest(BaseModel):
    name: str = Field(default="Interactive Edit Revision", description="Human-readable revision label")
    transforms: Optional[Dict[str, float]] = Field(default_factory=dict, description="Position, rotation, scale")
    material_overrides: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Roughness, metallic, color, texture map")
    geometry_diff: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Deleted faces, edited vertices count")
    manually_edited_ratio: Optional[float] = Field(default=0.0, ge=0.0, le=1.0)
    modified_glb_base64: Optional[str] = Field(default=None, description="Optional exported GLB binary in base64")


class AssetRevisionResponse(BaseModel):
    revision_id: str
    asset_id: str
    revision_number: int
    name: str
    transforms: Dict[str, float]
    material_overrides: Dict[str, Any]
    vertex_count: int
    face_count: int
    manually_edited_ratio: float
    created_at: str


class MeshDiagnosticsResponse(BaseModel):
    asset_id: str
    is_watertight: bool
    is_winding_consistent: bool
    non_manifold_edges_count: int
    degenerate_faces_count: int
    isolated_vertices_count: int
    euler_characteristic: int
    surface_area_cm2: float
    volume_cm3: float
    bounding_box_dimensions_cm: Dict[str, float]  # width, height, depth
    calibration_status: Optional[str] = "UNCALIBRATED"
    measurement_disclaimer: Optional[str] = (
        "Dimensions are relative to reconstruction coordinate system. "
        "Calibrate with physical scale reference for absolute measurements."
    )


class GeometryEditRequest(BaseModel):
    operation: str = Field(..., description="delete_faces, laplacian_smooth, decimate, remove_isolated")
    face_indices: Optional[List[int]] = Field(default_factory=list, description="Target face indices to delete or modify")
    vertex_indices: Optional[List[int]] = Field(default_factory=list, description="Target vertex indices to smooth")
    smoothing_factor: Optional[float] = Field(default=0.5, ge=0.0, le=1.0)
    target_face_count: Optional[int] = Field(default=None, ge=100)
