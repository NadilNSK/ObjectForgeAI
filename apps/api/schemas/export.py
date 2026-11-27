"""
apps/api/schemas/export.py

Pydantic v2 schemas for multi-format 3D digital asset exports,
PBR ORM texture packing, LOD bundles, and external tool integration packages.
"""

from datetime import datetime
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class ExportPreset(str, Enum):
    BLENDER = "blender"
    UNREAL_ENGINE = "unreal"
    UNITY = "unity"
    PRINTING_3D = "printing_3d"
    WEB_LOD = "web_lod"
    APPLE_ARKIT = "apple_arkit"
    CUSTOM = "custom"


class ExportFormat(str, Enum):
    GLB = "glb"
    GLTF = "gltf"
    OBJ = "obj"
    FBX = "fbx"
    BLEND = "blend"
    STL = "stl"
    PLY = "ply"
    USDZ = "usdz"


class CoordinateConvention(str, Enum):
    Y_UP = "y_up"
    Z_UP = "z_up"


class UnitScale(str, Enum):
    METERS = "meters"
    CENTIMETERS = "centimeters"
    MILLIMETERS = "millimeters"
    INCHES = "inches"


class AssetExportRequest(BaseModel):
    preset: ExportPreset = Field(default=ExportPreset.CUSTOM, description="Target destination preset")
    formats: List[ExportFormat] = Field(
        default_factory=lambda: [ExportFormat.GLB],
        description="List of formats to export (.glb, .fbx, .obj, .blend, .stl, .ply, .usdz)",
    )
    coordinate_system: CoordinateConvention = Field(
        default=CoordinateConvention.Y_UP,
        description="Target coordinate system (Y-up for WebGL/Blender/Unity, Z-up for Unreal/3D Printing)",
    )
    unit_scale: UnitScale = Field(
        default=UnitScale.METERS,
        description="Physical unit scale (meters, centimeters, millimeters, inches)",
    )
    texture_resolution: int = Field(
        default=2048,
        description="PBR texture resolution (1024, 2048, 4096)",
    )
    include_lods: bool = Field(
        default=True,
        description="Whether to generate and package discrete LODs (LOD0, LOD1, LOD2)",
    )
    include_orm_texture: bool = Field(
        default=True,
        description="Whether to bake and package game-ready packed ORM (Occlusion, Roughness, Metallic) texture",
    )
    include_blender_script: bool = Field(
        default=True,
        description="Whether to bundle a Python companion script for automated import into Blender",
    )
    revision_id: Optional[str] = Field(
        default=None,
        description="Specific revision snapshot to export, or None for latest active revision/geometry",
    )


class ExportManifest(BaseModel):
    export_id: str
    asset_id: str
    project_id: str
    created_at: str
    preset: str
    formats: List[str]
    coordinate_system: str
    unit_scale: str
    scale_factor_applied: float
    vertex_count: int
    face_count: int
    bounding_box_dimensions: Dict[str, float]
    packaged_files: List[str]
    pbr_maps_included: List[str]
    lods_included: List[str]
    provenance_summary: Dict[str, Any]
    target_engine_notes: str

    model_config = ConfigDict(from_attributes=True)


class AssetExportResponse(BaseModel):
    export_id: str
    asset_id: str
    project_id: str
    package_filename: str
    file_size_bytes: int
    download_url: str
    formats: List[str]
    preset: str
    manifest: Dict[str, Any]
    created_at: str

    model_config = ConfigDict(from_attributes=True)
