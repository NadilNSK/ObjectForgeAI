"""
packages/contracts/models.py

Versioned typed data contracts for ObjectForge AI.
Defines all Pydantic v2 domain models covering evidence, recognition, guidance,
reconstruction, provenance, quality analysis, and asset exports.
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field, HttpUrl, ConfigDict

from packages.contracts.enums import (
    ContractVersion,
    InputModality,
    OutputFormat,
    ReconstructionMode,
    CaptureQualityProfile,
    ProcessingStatus,
    GeometryProvenance,
    ObjectCategory,
    MaterialType,
    SurfaceFinish,
    SymmetryType,
    QualityRating,
)


class BaseContract(BaseModel):
    """Base class for all versioned ObjectForge AI contracts."""
    contract_version: ContractVersion = Field(
        default=ContractVersion.V1_0,
        description="Semantic version of this contract schema."
    )

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"version": "1.0.0"}
    )


class EvidenceItem(BaseContract):
    """Single photographic or video piece of evidence."""
    id: str = Field(..., description="Unique evidence item UUID.")
    uri: str = Field(..., description="Storage URI or relative filepath of evidence asset.")
    filename: str = Field(..., description="Original uploaded filename.")
    modality: InputModality = Field(..., description="Modality of evidence.")
    format: str = Field(..., description="File extension / codec format (e.g. 'jpg', 'png', 'mp4').")
    width: int = Field(..., ge=1, description="Horizontal pixel dimension.")
    height: int = Field(..., ge=1, description="Vertical pixel dimension.")
    file_size_bytes: int = Field(..., ge=1, description="File size in bytes.")
    checksum_sha256: str = Field(..., description="Cryptographic SHA-256 hash.")
    captured_at: Optional[datetime] = Field(default=None, description="Timestamp extracted from EXIF metadata.")
    exif_metadata: Dict[str, Any] = Field(default_factory=dict, description="Extracted camera and lens EXIF tags.")
    is_primary_reference: bool = Field(default=False, description="Whether this is the user's initial reference view.")


class EvidenceCollection(BaseContract):
    """Aggregated bundle of evidence items for a reconstruction project."""
    id: str = Field(..., description="Unique collection UUID.")
    project_id: str = Field(..., description="Parent project UUID.")
    items: List[EvidenceItem] = Field(default_factory=list, description="List of evidence items.")
    primary_reference_id: Optional[str] = Field(default=None, description="ID of primary reference item.")
    capture_profile: CaptureQualityProfile = Field(
        default=CaptureQualityProfile.STANDARD,
        description="Target capture density profile."
    )
    total_size_bytes: int = Field(default=0, ge=0, description="Cumulative size of all evidence files.")
    is_validated: bool = Field(default=False, description="Whether evidence has passed validation.")


class ObjectDetection(BaseContract):
    """2D localized object detected in an evidence frame."""
    id: str = Field(..., description="Detection instance UUID.")
    evidence_id: str = Field(..., description="Source evidence item UUID.")
    label: str = Field(..., description="Predicted open-vocabulary object name.")
    category: ObjectCategory = Field(default=ObjectCategory.UNKNOWN, description="Broad semantic category.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score [0.0, 1.0].")
    bounding_box_2d: Tuple[float, float, float, float] = Field(
        ...,
        description="Normalized coordinates: (ymin, xmin, ymax, xmax) in [0.0, 1.0]."
    )
    is_target: bool = Field(default=False, description="Whether this is selected as the 3D reconstruction target.")
    is_user_confirmed: bool = Field(default=False, description="Whether user verified or manually corrected label.")


class ObjectComponent(BaseContract):
    """Identifiable physical sub-component of an object."""
    id: str = Field(..., description="Component instance UUID.")
    name: str = Field(..., description="Component designation (e.g. 'lens', 'barrel', 'switch', 'legs').")
    description: Optional[str] = Field(default=None, description="Functional or visual description.")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="Component identification confidence.")
    is_required_for_completeness: bool = Field(
        default=True,
        description="Whether full 3D asset is incomplete without this component."
    )
    visible_in_evidence_ids: List[str] = Field(
        default_factory=list,
        description="List of evidence item IDs where this component is visible."
    )


class MaterialEstimate(BaseContract):
    """Estimated physical material and optical properties."""
    primary_material: MaterialType = Field(default=MaterialType.UNKNOWN, description="Dominant material category.")
    surface_finish: SurfaceFinish = Field(default=SurfaceFinish.SMOOTH, description="Micro-surface finish.")
    estimated_roughness: float = Field(default=0.5, ge=0.0, le=1.0, description="Estimated PBR roughness.")
    estimated_metallic: float = Field(default=0.0, ge=0.0, le=1.0, description="Estimated PBR metallic factor.")
    is_transparent: bool = Field(default=False, description="Whether transparency or refraction was detected.")
    is_reflective: bool = Field(default=False, description="Whether specular reflections are prominent.")
    confidence: float = Field(default=0.7, ge=0.0, le=1.0, description="Material prediction certainty.")
    uncertainty_notes: List[str] = Field(default_factory=list, description="Caveats regarding uncalibrated optics.")


class ObjectAnalysis(BaseContract):
    """Deep structural and optical understanding of the target object."""
    id: str = Field(..., description="Analysis instance UUID.")
    target_detection_id: str = Field(..., description="Associated target detection UUID.")
    detected_category: ObjectCategory = Field(..., description="Identified object category.")
    detailed_description: str = Field(..., description="Dense semantic description of the object.")
    symmetry: SymmetryType = Field(default=SymmetryType.UNKNOWN, description="Structural symmetry classification.")
    components: List[ObjectComponent] = Field(default_factory=list, description="Identified physical components.")
    material_estimate: MaterialEstimate = Field(
        default_factory=MaterialEstimate,
        description="Optical and material property estimation."
    )
    geometric_complexity_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Relative complexity score: 0.0 (simple cube) to 1.0 (fine lattice/filigree)."
    )
    has_concavities: bool = Field(default=False, description="Whether object features deep hollows or cavities.")
    has_thin_structures: bool = Field(default=False, description="Whether thin wires/sheets are present.")


class SegmentationResult(BaseContract):
    """High-precision alpha matte or polygon contour isolating target object."""
    id: str = Field(..., description="Segmentation UUID.")
    evidence_id: str = Field(..., description="Evidence item UUID.")
    detection_id: str = Field(..., description="Associated object detection UUID.")
    mask_uri: str = Field(..., description="Storage URI for binary alpha mask PNG.")
    foreground_ratio: float = Field(..., ge=0.0, le=1.0, description="Fraction of frame occupied by object.")
    confidence: float = Field(default=0.9, ge=0.0, le=1.0, description="Mask edge confidence.")


class TrackingResult(BaseContract):
    """Temporal tracking of an object across video frames."""
    id: str = Field(..., description="Tracking UUID.")
    video_evidence_id: str = Field(..., description="Source video evidence UUID.")
    target_detection_id: str = Field(..., description="Target object identifier.")
    tracked_frames_count: int = Field(..., ge=1, description="Number of frames object was tracked.")
    average_confidence: float = Field(..., ge=0.0, le=1.0, description="Mean tracking confidence across trajectory.")
    occlusion_intervals: List[Tuple[int, int]] = Field(
        default_factory=list,
        description="Frame index ranges (start, end) where object was occluded."
    )


class EvidenceQualityReport(BaseContract):
    """Technical quality validation for an evidence item."""
    evidence_id: str = Field(..., description="Audited evidence item UUID.")
    is_valid_format: bool = Field(..., description="Whether file format decoded cleanly.")
    resolution_width: int = Field(..., ge=1, description="Measured width.")
    resolution_height: int = Field(..., ge=1, description="Measured height.")
    sharpness_score: float = Field(..., ge=0.0, description="Laplacian variance sharpness measurement.")
    contrast_score: float = Field(..., ge=0.0, description="RMS contrast value.")
    has_motion_blur: bool = Field(default=False, description="Whether motion blur exceeds safe threshold.")
    has_overexposure: bool = Field(default=False, description="Whether clipping/blown highlights are excessive.")
    is_duplicate: bool = Field(default=False, description="Whether frame is duplicate of another item.")
    duplicate_of_id: Optional[str] = Field(default=None, description="UUID of original item if duplicate.")
    reconstruction_feasibility: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Feasibility score for 3D reconstruction [0.0, 1.0]."
    )
    issues: List[str] = Field(default_factory=list, description="Identified quality defects.")
    actionable_remedies: List[str] = Field(default_factory=list, description="Actionable instructions to fix issues.")


class CaptureRecommendation(BaseContract):
    """Interactive capture instruction tailored to the target object."""
    step_number: int = Field(..., ge=1, description="Sequence step index.")
    title: str = Field(..., description="Short imperative action title.")
    instruction: str = Field(..., description="Detailed capture guideline.")
    target_viewpoint: str = Field(..., description="e.g. 'front_level', 'rear_level', 'top_45_deg', 'underside'.")
    target_component: Optional[str] = Field(default=None, description="Specific component to focus on.")
    is_mandatory: bool = Field(default=False, description="Whether this angle is critical for reconstruction.")
    example_good_uri: Optional[str] = Field(default=None, description="URI of reference image showing good capture.")
    example_bad_uri: Optional[str] = Field(default=None, description="URI of reference image showing common mistake.")


class CameraPose(BaseContract):
    """Estimated external and internal camera parameters for an evidence frame."""
    evidence_id: str = Field(..., description="Evidence item UUID.")
    rotation_matrix: List[List[float]] = Field(
        ...,
        description="3x3 world-to-camera rotation matrix."
    )
    translation_vector: List[float] = Field(
        ...,
        description="3-element translation vector [tx, ty, tz]."
    )
    focal_length_pixels: float = Field(..., ge=1.0, description="Calibrated focal length in pixels.")
    principal_point: Tuple[float, float] = Field(..., description="(cx, cy) optical center coordinates.")
    reprojection_error_pixels: float = Field(
        ...,
        ge=0.0,
        description="Mean reprojection error in pixels."
    )
    matched_features_count: int = Field(default=0, ge=0, description="Number of registered inlier keypoints.")


class CoverageReport(BaseContract):
    """3D spherical camera coverage and spatial viewpoint density."""
    registered_views_count: int = Field(..., ge=0, description="Number of cameras successfully registered.")
    unregistered_views_count: int = Field(..., ge=0, description="Number of rejected / dropped cameras.")
    estimated_coverage_percent: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Estimated 360-degree surface coverage percentage."
    )
    missing_viewpoint_angles: List[str] = Field(
        default_factory=list,
        description="Angles with sparse or zero coverage (e.g. 'underside', 'top_zenith')."
    )
    is_reconstruction_ready: bool = Field(
        ...,
        description="Whether coverage is sufficient for requested mode."
    )


class ReconstructionPlan(BaseContract):
    """Engine and pipeline orchestration plan."""
    id: str = Field(..., description="Plan UUID.")
    project_id: str = Field(..., description="Associated project UUID.")
    recommended_mode: ReconstructionMode = Field(..., description="System recommended reconstruction mode.")
    selected_mode: ReconstructionMode = Field(..., description="User confirmed reconstruction mode.")
    target_quality: CaptureQualityProfile = Field(..., description="Quality target.")
    recommended_engine: str = Field(..., description="Engine adapter ID (e.g. 'triposr_v1', 'colmap_openmvs').")
    pipeline_steps: List[str] = Field(..., description="Ordered pipeline execution steps.")
    estimated_duration_seconds: float = Field(..., ge=0.0, description="Estimated processing wall time.")
    estimated_vram_mb: int = Field(..., ge=0, description="Estimated peak VRAM budget in megabytes.")


class ReconstructionRequest(BaseContract):
    """Dispatch request to launch a 3D reconstruction job."""
    id: str = Field(..., description="Job execution UUID.")
    project_id: str = Field(..., description="Parent project UUID.")
    evidence_collection_id: str = Field(..., description="Collection of evidence assets.")
    target_object_id: str = Field(..., description="UUID of confirmed target object.")
    plan: ReconstructionPlan = Field(..., description="Resolved execution plan.")
    output_formats: List[OutputFormat] = Field(
        default=[OutputFormat.GLB, OutputFormat.OBJ],
        description="Target 3D serialization formats."
    )
    user_notes: Optional[str] = Field(default=None, description="Optional user annotations.")


class ProvenanceBreakdown(BaseContract):
    """Detailed attribution of surface geometry origins."""
    percentage_evidence_observed: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Surface percentage derived directly from verified visual parallax / depth."
    )
    percentage_surface_interpolated: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Surface percentage closed via geometric manifold smoothing / interpolation."
    )
    percentage_ai_estimated: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Surface percentage generated by neural priors (unobserved geometry)."
    )


class ReconstructionResult(BaseContract):
    """Output artifacts and geometry metrics from a reconstruction run."""
    id: str = Field(..., description="Result instance UUID.")
    request_id: str = Field(..., description="Associated request job UUID.")
    status: ProcessingStatus = Field(..., description="Execution completion status.")
    primary_asset_uri: Optional[str] = Field(default=None, description="URI of primary GLB model.")
    raw_mesh_uri: Optional[str] = Field(default=None, description="URI of unoptimized raw geometry.")
    blend_project_uri: Optional[str] = Field(default=None, description="URI of native Blender .blend file.")
    secondary_assets: Dict[str, str] = Field(default_factory=dict, description="Format to URI mapping (OBJ, MTL, etc).")
    vertex_count: int = Field(default=0, ge=0, description="Indexed vertex count.")
    face_count: int = Field(default=0, ge=0, description="Polygon face count.")
    is_watertight: bool = Field(default=False, description="Whether mesh forms a closed manifold solid.")
    bounding_box_extents: List[float] = Field(
        default_factory=list,
        description="[dx, dy, dz] bounding box extents."
    )
    provenance: ProvenanceBreakdown = Field(
        default_factory=lambda: ProvenanceBreakdown(
            percentage_evidence_observed=0.0,
            percentage_surface_interpolated=0.0,
            percentage_ai_estimated=100.0
        ),
        description="Geometry provenance breakdown."
    )
    execution_metrics: Dict[str, Any] = Field(default_factory=dict, description="Timing, RAM, and VRAM profile.")
    error_messages: List[str] = Field(default_factory=list, description="Errors encountered during execution.")


class AssetQualityReport(BaseContract):
    """Objective multi-criterion quality validation of a reconstructed 3D asset."""
    id: str = Field(..., description="Quality report UUID.")
    result_id: str = Field(..., description="Associated reconstruction result UUID.")
    silhouette_iou: float = Field(..., ge=0.0, le=1.0, description="Projected silhouette IoU.")
    silhouette_precision: float = Field(..., ge=0.0, le=1.0, description="Silhouette precision.")
    silhouette_recall: float = Field(..., ge=0.0, le=1.0, description="Silhouette recall.")
    chamfer_distance: Optional[float] = Field(default=None, ge=0.0, description="Chamfer distance to reference if available.")
    f_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="F-score at distance threshold.")
    is_watertight: bool = Field(..., description="Watertightness check.")
    has_self_intersections: bool = Field(default=False, description="Self-intersection check.")
    main_component_ratio: float = Field(..., ge=0.0, le=1.0, description="Fraction of faces in primary component.")
    quality_rating: QualityRating = Field(..., description="Overall categorized quality tier.")
    defect_notes: List[str] = Field(default_factory=list, description="Diagnostic defect observations.")


class ExportedAsset(BaseContract):
    """Downloadable client-ready packaged 3D asset."""
    id: str = Field(..., description="Export instance UUID.")
    result_id: str = Field(..., description="Reconstruction result UUID.")
    format: OutputFormat = Field(..., description="File format.")
    file_uri: str = Field(..., description="Storage URI.")
    file_size_bytes: int = Field(..., ge=1, description="Size on disk in bytes.")
    includes_embedded_textures: bool = Field(default=True, description="Whether textures are embedded in single binary.")
    includes_vertex_colors: bool = Field(default=True, description="Whether vertex color attributes are preserved.")
    download_url: Optional[str] = Field(default=None, description="Pre-signed download URL.")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp.")
