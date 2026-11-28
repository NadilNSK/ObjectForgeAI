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
    ProvenanceSource,
    DetectionMethod,
    ComponentDetectionStatus,
    SelectionMode,
    ProvenanceLabelSource,
    SegmentationPromptType,
    MaskOperationType,
    SegmentationStatus,
    ReconstructionDownstreamAction,
    ReadinessStatus,
    ReconstructionReadinessMode,
    DefectSeverity,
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
    pixel_bounding_box: Optional[Tuple[int, int, int, int]] = Field(
        default=None,
        description="Pixel coordinates: (ymin, xmin, ymax, xmax)."
    )
    is_target: bool = Field(default=False, description="Whether this is selected as the 3D reconstruction target.")
    is_user_confirmed: bool = Field(default=False, description="Whether user verified or manually corrected label.")
    detection_method: DetectionMethod = Field(
        default=DetectionMethod.STANDARD_YOLO,
        description="Detection method used to produce this localization."
    )
    source_type: ProvenanceSource = Field(
        default=ProvenanceSource.MODEL_ESTIMATED,
        description="Provenance of this detection."
    )
    model_name: Optional[str] = Field(default=None, description="Model identifier used for detection.")
    model_version: Optional[str] = Field(default=None, description="Model revision or checkpoint identifier.")
    heuristic_score: Optional[float] = Field(
        default=None,
        description="Heuristic ranking or saliency score if proposed via non-neural heuristics."
    )
    provenance_label_source: ProvenanceLabelSource = Field(
        default=ProvenanceLabelSource.NEURAL_DETECTION,
        description="Source origin of the assigned label."
    )
    warnings: List[str] = Field(default_factory=list, description="Warnings encountered during detection.")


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
    bounding_box_2d: Optional[Tuple[float, float, float, float]] = Field(
        default=None,
        description="Normalized coordinates: (ymin, xmin, ymax, xmax) in [0.0, 1.0] if localized."
    )
    pixel_bounding_box: Optional[Tuple[int, int, int, int]] = Field(
        default=None,
        description="Pixel coordinates: (ymin, xmin, ymax, xmax)."
    )
    status: ComponentDetectionStatus = Field(
        default=ComponentDetectionStatus.DETECTED,
        description="Detection status of the component."
    )
    source_type: ProvenanceSource = Field(
        default=ProvenanceSource.MODEL_ESTIMATED,
        description="Provenance of component identification."
    )


class ObjectCharacteristicItem(BaseContract):
    """Itemized physical or optical characteristic with explicit provenance."""
    property_name: str = Field(..., description="Name of characteristic (e.g. 'dominant_color', 'edge_density').")
    value: Any = Field(..., description="Measured or estimated value.")
    source_type: ProvenanceSource = Field(
        default=ProvenanceSource.HEURISTIC_ESTIMATE,
        description="Provenance source of this property."
    )
    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence if quantifiable."
    )
    uncertainty_notes: Optional[str] = Field(
        default=None,
        description="Caveats regarding measurement or lack of calibration."
    )


class ObjectCharacteristics(BaseContract):
    """Directly measured image-level characteristics of the target object."""
    dominant_colors_rgb: List[Tuple[int, int, int]] = Field(
        default_factory=list,
        description="Dominant RGB colors extracted from target region."
    )
    dominant_colors_hex: List[str] = Field(
        default_factory=list,
        description="Hexadecimal string representation of dominant colors."
    )
    brightness_mean: float = Field(default=0.5, ge=0.0, le=1.0, description="Mean normalized luminance [0, 1].")
    saturation_mean: float = Field(default=0.5, ge=0.0, le=1.0, description="Mean normalized color saturation [0, 1].")
    edge_density: float = Field(default=0.1, ge=0.0, le=1.0, description="High-frequency Sobel/Canny edge density.")
    aspect_ratio: float = Field(default=1.0, ge=0.01, description="Bounding box aspect ratio (width / height).")
    axis_aligned_bbox_aspect_ratio: Optional[float] = Field(
        default=None,
        description="Aspect ratio (width / height) of the axis-aligned bounding box."
    )
    oriented_bbox_aspect_ratio: Optional[float] = Field(
        default=None,
        description="Aspect ratio (length / width) of the minimum-area oriented bounding box."
    )
    foreground_pixel_aspect_ratio: Optional[float] = Field(
        default=None,
        description="Aspect ratio computed strictly over foreground mask pixels via PCA / moments."
    )
    mask_derived: bool = Field(
        default=False,
        description="Whether characteristics were calculated strictly from high-precision foreground mask."
    )
    highlight_ratio: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Ratio of highlight/clipping pixels (>95% intensity)."
    )
    background_contamination_risk: str = Field(
        default="medium",
        description="Risk of background contamination within bounding box ('low', 'medium', 'high')."
    )
    itemized_properties: List[ObjectCharacteristicItem] = Field(
        default_factory=list,
        description="Itemized properties with individual provenance tags."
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
    source_type: ProvenanceSource = Field(
        default=ProvenanceSource.HEURISTIC_ESTIMATE,
        description="Provenance of material estimate."
    )


class TargetSelection(BaseContract):
    """Target object selection payload supporting manual and automatic workflows."""
    selected_detection_id: Optional[str] = Field(
        default=None,
        description="UUID of selected ObjectDetection record."
    )
    manual_bounding_box_2d: Optional[Tuple[float, float, float, float]] = Field(
        default=None,
        description="Manual normalized bounding box (ymin, xmin, ymax, xmax)."
    )
    user_label: Optional[str] = Field(
        default=None,
        description="User-provided or edited target object label."
    )
    user_category: Optional[ObjectCategory] = Field(
        default=None,
        description="User-selected category override."
    )
    selection_mode: SelectionMode = Field(
        default=SelectionMode.AUTOMATIC_SUGGESTION,
        description="Mode of target selection."
    )
    is_reversible: bool = Field(
        default=True,
        description="Whether target selection can be changed by the user."
    )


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
    characteristics: Optional[ObjectCharacteristics] = Field(
        default=None,
        description="Image-level photometric and geometric characteristics."
    )
    geometric_complexity_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Relative complexity score: 0.0 (simple cube) to 1.0 (fine lattice/filigree)."
    )
    has_concavities: bool = Field(default=False, description="Whether object features deep hollows or cavities.")
    has_thin_structures: bool = Field(default=False, description="Whether thin wires/sheets are present.")
    provenance: ProvenanceSource = Field(
        default=ProvenanceSource.MODEL_ESTIMATED,
        description="Primary provenance source."
    )


class SegmentationPrompt(BaseContract):
    """Multimodal prompt specifying target object for segmentation."""
    prompt_type: SegmentationPromptType = Field(
        default=SegmentationPromptType.BOUNDING_BOX,
        description="Type of prompt representation provided."
    )
    bounding_box: Optional[Tuple[float, float, float, float]] = Field(
        default=None,
        description="Normalized coordinates: (ymin, xmin, ymax, xmax) in [0.0, 1.0]."
    )
    pixel_bounding_box: Optional[Tuple[int, int, int, int]] = Field(
        default=None,
        description="Pixel coordinates: (ymin, xmin, ymax, xmax)."
    )
    points: Optional[List[Tuple[float, float]]] = Field(
        default=None,
        description="List of normalized (y, x) prompt points in [0.0, 1.0]."
    )
    point_labels: Optional[List[int]] = Field(
        default=None,
        description="Point labels: 1 for positive (foreground), 0 for negative (background)."
    )
    pixel_points: Optional[List[Tuple[int, int]]] = Field(
        default=None,
        description="List of pixel (y, x) prompt points."
    )
    polygon_coordinates: Optional[List[Tuple[float, float]]] = Field(
        default=None,
        description="List of normalized (y, x) polygon vertices."
    )
    brush_stroke_uri: Optional[str] = Field(
        default=None,
        description="URI or relative path to rasterized user brush overlay."
    )
    text_query: Optional[str] = Field(
        default=None,
        description="Text prompt or label guiding segmentation."
    )


class SegmentationCandidate(BaseContract):
    """Candidate mask generated by multimodal segmentation model."""
    id: str = Field(..., description="Unique candidate UUID.")
    candidate_index: int = Field(default=0, ge=0, description="Model output candidate slot index.")
    predicted_iou: float = Field(..., ge=0.0, le=1.0, description="Model internal confidence / predicted IoU.")
    stability_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Threshold jitter stability score.")
    mask_uri: str = Field(..., description="Storage URI for binary candidate mask PNG.")
    foreground_pixel_count: int = Field(default=0, ge=0, description="Total foreground mask pixels.")
    foreground_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of frame occupied.")
    is_selected: bool = Field(default=False, description="Whether this candidate is the active selection.")


class MaskArtifact(BaseContract):
    """Bundle of serialized mask and foreground visual artifacts."""
    id: str = Field(..., description="Mask artifact bundle UUID.")
    evidence_id: str = Field(..., description="Source evidence UUID.")
    binary_mask_uri: str = Field(..., description="URI for binary mask PNG (0 or 255).")
    transparent_foreground_uri: str = Field(..., description="URI for 4-channel RGBA PNG with alpha cutout.")
    contour_overlay_uri: str = Field(..., description="URI for visual verification image with drawn contours.")
    alpha_matte_uri: Optional[str] = Field(default=None, description="URI for 8-bit soft alpha matte if computed.")
    width: int = Field(..., ge=1, description="Mask width in pixels.")
    height: int = Field(..., ge=1, description="Mask height in pixels.")
    foreground_pixel_count: int = Field(..., ge=0, description="Number of foreground pixels.")
    foreground_ratio: float = Field(..., ge=0.0, le=1.0, description="Foreground occupancy ratio.")
    bounding_box_pixel: Tuple[int, int, int, int] = Field(..., description="Tight mask pixel bbox (ymin, xmin, ymax, xmax).")
    bounding_box_normalized: Tuple[float, float, float, float] = Field(..., description="Normalized bbox.")
    oriented_bounding_box: Optional[List[Tuple[float, float]]] = Field(
        default=None,
        description="Corners of minimum-area oriented bounding box [(x,y), ...]."
    )
    oriented_aspect_ratio: Optional[float] = Field(
        default=None,
        ge=0.01,
        description="Oriented length-to-width ratio."
    )


class MaskRevision(BaseContract):
    """Audit trail record for an interactive mask correction step."""
    revision_id: str = Field(..., description="Unique revision UUID.")
    parent_revision_id: Optional[str] = Field(default=None, description="Previous revision UUID in undo stack.")
    operation: MaskOperationType = Field(..., description="Operation performed.")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Operation specific parameters.")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Modification timestamp.")
    description: str = Field(..., description="Human-readable description of change.")
    mask_uri: str = Field(..., description="URI of resulting mask PNG.")


class MaskQualityReport(BaseContract):
    """Quantitative quality assessment and defect diagnostics for a segmentation mask."""
    is_empty: bool = Field(..., description="True if mask has 0 foreground pixels.")
    is_full_frame: bool = Field(..., description="True if mask occupies >= 99% of frame.")
    foreground_pixel_count: int = Field(..., ge=0, description="Active foreground pixel count.")
    foreground_ratio: float = Field(..., ge=0.0, le=1.0, description="Foreground occupancy ratio.")
    boundary_complexity_score: float = Field(
        ...,
        ge=0.0,
        description="Isoperimetric quotient or perimeter-to-area complexity."
    )
    connected_components_count: int = Field(..., ge=0, description="Number of disjoint connected components.")
    thin_structures_preserved: bool = Field(
        default=True,
        description="Whether thin components (straps, laces, legs) were preserved without truncation."
    )
    holes_count: int = Field(default=0, ge=0, description="Number of interior background holes.")
    predicted_iou: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Model internal predicted IoU.")
    ground_truth_iou: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Measured IoU vs verified ground truth.")
    dice_coefficient: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Measured Dice coefficient vs ground truth.")
    boundary_f_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Boundary F1 score at distance threshold.")
    quality_rating: QualityRating = Field(default=QualityRating.ACCEPTABLE, description="Categorized quality tier.")
    warnings: List[str] = Field(default_factory=list, description="Quality defects or anomalies detected.")


class ForegroundExtractionResult(BaseContract):
    """Result of compositing and extracting clean foreground imagery."""
    id: str = Field(..., description="Extraction result UUID.")
    evidence_id: str = Field(..., description="Source evidence UUID.")
    rgba_png_uri: str = Field(..., description="URI for transparent RGBA PNG cutout.")
    masked_preview_uri: str = Field(..., description="URI for preview on neutral solid background.")
    alpha_matting_applied: bool = Field(default=False, description="Whether soft boundary matting was applied.")
    dimensions: Tuple[int, int] = Field(..., description="(width, height) pixel resolution.")
    exif_preserved: bool = Field(default=True, description="Whether camera metadata and orientation were preserved.")


class SegmentationResult(BaseContract):
    """High-precision alpha matte or polygon contour isolating target object."""
    id: str = Field(..., description="Segmentation UUID.")
    evidence_id: str = Field(..., description="Evidence item UUID.")
    detection_id: Optional[str] = Field(default=None, description="Associated object detection UUID.")
    mask_uri: str = Field(..., description="Storage URI for binary alpha mask PNG.")
    foreground_ratio: float = Field(..., ge=0.0, le=1.0, description="Fraction of frame occupied by object.")
    confidence: float = Field(default=0.9, ge=0.0, le=1.0, description="Mask edge confidence.")
    model_name: Optional[str] = Field(default=None, description="Segmentation engine / model identifier.")
    model_version: Optional[str] = Field(default=None, description="Segmentation weights revision.")
    device_used: str = Field(default="cpu", description="Compute device used ('cpu', 'cuda').")
    inference_duration_seconds: float = Field(default=0.0, ge=0.0, description="Segmentation inference time.")
    primary_prompt: Optional[SegmentationPrompt] = Field(default=None, description="Prompt used to generate mask.")
    candidates: List[SegmentationCandidate] = Field(default_factory=list, description="Alternative mask candidates.")
    selected_candidate_index: int = Field(default=0, ge=0, description="Index of selected candidate.")
    mask_artifact: Optional[MaskArtifact] = Field(default=None, description="Generated visual and binary artifacts.")
    quality_report: Optional[MaskQualityReport] = Field(default=None, description="Detailed mask quality metrics.")
    revisions: List[MaskRevision] = Field(default_factory=list, description="Revision history of edits.")
    foreground_extraction: Optional[ForegroundExtractionResult] = Field(default=None, description="Cutout extraction.")
    status: SegmentationStatus = Field(
        default=SegmentationStatus.SUCCESS,
        description="Explicit segmentation outcome status."
    )
    suitability_report: Optional["SegmentationSuitabilityReport"] = Field(
        default=None,
        description="Reconstruction suitability evaluation and downstream action prescription."
    )
    adaptive_selection: Optional["AdaptiveEngineSelection"] = Field(
        default=None,
        description="Adaptive engine selection justification and memory estimate."
    )
    warnings: List[str] = Field(default_factory=list, description="Diagnostic warnings.")


class AdaptiveEngineSelection(BaseContract):
    """Metadata regarding adaptive segmentation model selection."""
    selected_engine_id: str = Field(..., description="Chosen segmentation engine identifier.")
    selected_model_name: str = Field(..., description="Resolved model checkpoint.")
    selection_reason: str = Field(..., description="Justification based on hardware, resolution, or scene complexity.")
    estimated_vram_mb: int = Field(default=0, ge=0, description="Estimated VRAM allocation in MB.")
    estimated_ram_mb: int = Field(default=1024, ge=0, description="Estimated system RAM allocation in MB.")
    high_resolution_enabled: bool = Field(default=False, description="Whether padded crops or multi-scale tiling are active.")
    fallback_engine_id: Optional[str] = Field(default="grabcut_classic", description="Fallback engine if neural prior fails.")


class SegmentationSuitabilityReport(BaseContract):
    """Structured segmentation assessment for downstream 3D reconstruction."""
    evidence_id: str = Field(..., description="Evidence item identifier.")
    target_id: Optional[str] = Field(default=None, description="Target object identifier.")
    selected_mask_uri: str = Field(..., description="URI to active mask PNG.")
    segmentation_engine: str = Field(..., description="Engine used to generate mask.")
    segmentation_status: SegmentationStatus = Field(
        default=SegmentationStatus.SUCCESS,
        description="Explicit outcome status."
    )
    prompt_provenance: str = Field(default="bounding_box", description="Provenance of prompt utilized.")
    model_quality_score: float = Field(default=0.8, ge=0.0, le=1.0, description="Model-internal quality score.")
    heuristic_diagnostics: Dict[str, Any] = Field(default_factory=dict, description="Heuristic indicators.")
    measured_metrics: Optional[Dict[str, float]] = Field(default=None, description="Measured metrics if reference mask exists.")
    potential_missing_components: List[str] = Field(default_factory=list, description="Suspected missing parts.")
    potential_background_leakage: bool = Field(default=False, description="Flag indicating background spillover risk.")
    boundary_uncertainty_score: float = Field(default=0.1, ge=0.0, le=1.0, description="Estimated edge uncertainty [0, 1].")
    user_review_status: str = Field(default="pending", description="Status of human verification.")
    recommended_downstream_action: ReconstructionDownstreamAction = Field(
        default=ReconstructionDownstreamAction.USE_ORIGINAL_IMAGE_AND_MASK,
        description="Prescriptive action for 3D reconstruction stages."
    )
    actionable_user_recommendations: List[str] = Field(default_factory=list, description="Remedies if correction needed.")
    technical_notes: List[str] = Field(default_factory=list, description="Diagnostic caveats.")


class SegmentationRequest(BaseContract):
    """Request payload for dispatching object segmentation."""
    evidence_id: str = Field(..., description="Evidence item to segment.")
    image_uri: str = Field(..., description="Path or URI to source image.")
    prompts: List[SegmentationPrompt] = Field(default_factory=list, description="List of prompts to evaluate.")
    target_detection: Optional[ObjectDetection] = Field(default=None, description="Optional target detection context.")
    device: str = Field(default="auto", description="Device request ('auto', 'cpu', 'cuda').")
    enable_alpha_matting: bool = Field(default=False, description="Whether to apply boundary alpha matting.")
    preserve_thin_components: bool = Field(default=True, description="Whether to protect thin structural features.")
    quality_profile: CaptureQualityProfile = Field(
        default=CaptureQualityProfile.STANDARD,
        description="Quality profile for processing."
    )


class SegmentationBatchResult(BaseContract):
    """Batch segmentation execution result summary."""
    results: List[SegmentationResult] = Field(default_factory=list, description="Segmentation results per frame.")
    total_duration_seconds: float = Field(default=0.0, ge=0.0, description="Cumulative processing time.")
    success_count: int = Field(default=0, ge=0, description="Number of successful segmentations.")
    failure_count: int = Field(default=0, ge=0, description="Number of failed segmentations.")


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
    has_underexposure: bool = Field(default=False, description="Whether crushed shadows / underexposure are excessive.")
    shadow_clipping_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of crushed dark pixels.")
    highlight_clipping_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of blown highlight pixels.")
    foreground_occupancy_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Fraction of frame occupied by target object.")
    quality_rating: QualityRating = Field(default=QualityRating.GOOD, description="Overall categorized quality tier.")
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


class VisionInferenceResult(BaseContract):
    """Aggregated vision analysis result encapsulating detections, understanding, and recommendations."""
    id: str = Field(..., description="Unique vision inference result UUID.")
    evidence_id: str = Field(..., description="Source evidence item UUID.")
    image_uri: str = Field(..., description="Path or URI of processed evidence image.")
    image_width: int = Field(..., ge=1, description="Image horizontal pixel resolution.")
    image_height: int = Field(..., ge=1, description="Image vertical pixel resolution.")
    detections: List[ObjectDetection] = Field(default_factory=list, description="All detected objects in the scene.")
    target_detection: Optional[ObjectDetection] = Field(default=None, description="Primary selected target object.")
    target_selection: Optional[TargetSelection] = Field(default=None, description="Target selection parameters.")
    object_analysis: Optional[ObjectAnalysis] = Field(default=None, description="Deep semantic and structural analysis.")
    capture_recommendations: List[CaptureRecommendation] = Field(default_factory=list, description="Targeted capture guidelines.")
    device_used: str = Field(default="cpu", description="Actual compute device used ('cpu', 'cuda').")
    model_name: str = Field(..., description="Vision model identifier.")
    model_version: str = Field(..., description="Model revision/weights identifier.")
    processing_duration_seconds: float = Field(..., ge=0.0, description="Total execution duration in seconds.")
    warnings: List[str] = Field(default_factory=list, description="Warnings encountered during vision processing.")
    errors: List[str] = Field(default_factory=list, description="Errors encountered during vision processing.")


class EvidenceIngestionItemReport(BaseContract):
    """Validation report for an ingested individual evidence file."""
    evidence_id: str = Field(..., description="Unique evidence item UUID.")
    file_path: str = Field(..., description="Relative or absolute path to evidence file.")
    is_valid: bool = Field(..., description="Whether file exists, is non-empty, and decodes properly.")
    file_format: str = Field(..., description="Detected file extension/format.")
    file_size_bytes: int = Field(default=0, ge=0, description="Size on disk in bytes.")
    width: int = Field(default=0, ge=0, description="Frame width in pixels.")
    height: int = Field(default=0, ge=0, description="Frame height in pixels.")
    channels: int = Field(default=0, ge=0, description="Color channels count (e.g. 3 for RGB, 4 for RGBA).")
    orientation_exif: Optional[int] = Field(default=None, description="EXIF orientation tag if present.")
    is_corrupted: bool = Field(default=False, description="Whether file failed integrity decode.")
    is_video: bool = Field(default=False, description="Whether file is a video stream.")
    video_metadata: Optional[Dict[str, Any]] = Field(default=None, description="Video duration, fps, frame count, codec.")
    exceeds_limits: bool = Field(default=False, description="Whether file exceeds resolution or size limits.")
    warnings: List[str] = Field(default_factory=list, description="Format, decode, or dimension warnings.")


class EvidenceIngestionReport(BaseContract):
    """Batch ingestion audit report across an evidence dataset."""
    total_files_inspected: int = Field(default=0, ge=0, description="Total files examined.")
    valid_files_count: int = Field(default=0, ge=0, description="Successfully validated files.")
    corrupted_files_count: int = Field(default=0, ge=0, description="Corrupted or unreadable files.")
    rejected_files_count: int = Field(default=0, ge=0, description="Files rejected due to limits.")
    items: List[EvidenceIngestionItemReport] = Field(default_factory=list, description="Detailed per-item ingestion reports.")


class PairwiseMatch(BaseContract):
    """Pairwise feature matching result with geometric RANSAC verification."""
    image_a_id: str = Field(..., description="First image identifier.")
    image_b_id: str = Field(..., description="Second image identifier.")
    raw_matches_count: int = Field(default=0, ge=0, description="Number of putative descriptor matches.")
    inlier_matches_count: int = Field(default=0, ge=0, description="RANSAC-verified inlier keypoints count.")
    inlier_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Inlier matches divided by raw matches.")
    is_connected: bool = Field(default=False, description="Whether pair passes geometric connectivity threshold.")
    geometric_verification_model: str = Field(default="fundamental_matrix_ransac", description="Geometric model verified.")


class ConnectivityCluster(BaseContract):
    """A connected component of covisible images in the evidence graph."""
    cluster_id: int = Field(..., ge=0, description="Index of this connected component.")
    image_ids: List[str] = Field(default_factory=list, description="Evidence items in this cluster.")
    is_largest_component: bool = Field(default=False, description="Whether this is the primary cluster for SfM.")


class ConnectivityGraphReport(BaseContract):
    """Covisibility and feature connectivity graph across evidence collection."""
    total_images: int = Field(default=0, ge=0, description="Total image nodes.")
    connected_pairs_count: int = Field(default=0, ge=0, description="Total geometrically verified edges.")
    covisibility_density: float = Field(default=0.0, ge=0.0, le=1.0, description="Graph edge density ratio.")
    clusters: List[ConnectivityCluster] = Field(default_factory=list, description="Identified connected subgraphs.")
    largest_component_size: int = Field(default=0, ge=0, description="Number of images in largest cluster.")
    isolated_image_ids: List[str] = Field(default_factory=list, description="Orphaned images with 0 verified connections.")
    has_multiple_clusters: bool = Field(default=False, description="True if evidence splits into disjoint groups.")


class LightingConsistencyReport(BaseContract):
    """Photometric audit across multi-view evidence."""
    mean_luminance_variance: float = Field(default=0.0, ge=0.0, description="Variance in mean luminance across views.")
    color_temp_variance: float = Field(default=0.0, ge=0.0, description="Variance in RGB channel color temperature.")
    is_consistent: bool = Field(default=True, description="Whether illumination is sufficiently uniform for photogrammetry.")
    outlier_image_ids: List[str] = Field(default_factory=list, description="Images with extreme exposure discrepancies.")


class MultiImageAnalysisReport(BaseContract):
    """Composite multi-image relationship analysis report."""
    total_images: int = Field(default=0, ge=0, description="Number of images analyzed.")
    exact_duplicates_count: int = Field(default=0, ge=0, description="Identical SHA-256 collisions.")
    exact_duplicate_groups: List[List[str]] = Field(default_factory=list, description="Groups of identical file paths.")
    near_duplicates_count: int = Field(default=0, ge=0, description="Perceptual hash near-duplicate pairs.")
    near_duplicate_pairs: List[Tuple[str, str, float]] = Field(default_factory=list, description="Pairs with Hamming distance <= threshold.")
    lighting_consistency: LightingConsistencyReport = Field(default_factory=LightingConsistencyReport, description="Lighting uniformity.")
    connectivity_graph: ConnectivityGraphReport = Field(default_factory=ConnectivityGraphReport, description="Feature connectivity.")


class CaptureGuidanceReport(BaseContract):
    """Comprehensive object-aware capture guidance for user instructions."""
    profile: CaptureQualityProfile = Field(default=CaptureQualityProfile.STANDARD, description="Target capture profile.")
    target_object_label: str = Field(default="object", description="Identified or user-specified target object.")
    detected_category: ObjectCategory = Field(default=ObjectCategory.UNKNOWN, description="Semantic object classification.")
    recommended_min_photos: int = Field(default=16, ge=1, description="Minimum recommended photo count.")
    recommended_max_photos: int = Field(default=48, ge=1, description="Maximum recommended photo count.")
    recommended_elevation_rings: int = Field(default=2, ge=1, description="Recommended orbital elevation passes.")
    material_advice: List[str] = Field(default_factory=list, description="Guidelines for specular, transparent, or dark materials.")
    thin_component_advice: List[str] = Field(default_factory=list, description="Guidelines for fine or slender structures.")
    aperture_cavity_advice: List[str] = Field(default_factory=list, description="Guidelines for internal topological holes and bores.")
    video_capture_advice: List[str] = Field(default_factory=list, description="Guidelines for video or turntable capture.")
    metric_scale_advice: str = Field(default="Include metric scale marker for dimensional accuracy.", description="Scale marker recommendation.")
    recommendations: List[CaptureRecommendation] = Field(default_factory=list, description="Sequential interactive steps.")
    coverage_guideline_disclaimer: str = Field(
        default="Recommended image counts and ring patterns are capture guidelines and do not constitute guaranteed 3D accuracy.",
        description="Explicit limitation caveat."
    )


class ReconstructionReadinessReport(BaseContract):
    """Evaluation of evidence adequacy for various 3D reconstruction pipelines."""
    readiness_status: ReadinessStatus = Field(..., description="Overall readiness state.")
    recommended_mode: ReconstructionReadinessMode = Field(..., description="Recommended mode for downstream processing.")
    is_single_view_feasible: bool = Field(default=False, description="Whether single-view neural estimation can run.")
    is_photogrammetry_feasible: bool = Field(default=False, description="Whether multi-view SfM/MVS is feasible.")
    is_hybrid_feasible: bool = Field(default=False, description="Whether hybrid neural fusion is feasible.")
    readiness_reasons: List[str] = Field(default_factory=list, description="Diagnostic reasons supporting recommendation.")
    blockers: List[str] = Field(default_factory=list, description="Hard obstacles preventing reconstruction.")
    actionable_user_steps: List[str] = Field(default_factory=list, description="Corrective actions user should take.")
    estimated_photogrammetry_registration_rate: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Estimated fraction of images expected to register in SfM."
    )


class UnifiedEvidenceReport(BaseContract):
    """Master aggregated evidence analysis and guidance report for Phase 01C.4."""
    id: str = Field(..., description="Unique report UUID.")
    project_id: Optional[str] = Field(default=None, description="Project identifier.")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp.")
    ingestion: EvidenceIngestionReport = Field(..., description="Ingestion audit.")
    quality_reports: List[EvidenceQualityReport] = Field(default_factory=list, description="Per-frame quality audits.")
    multi_image: Optional[MultiImageAnalysisReport] = Field(default=None, description="Multi-image analysis.")
    guidance: CaptureGuidanceReport = Field(..., description="Object-aware capture guidance.")
    readiness: ReconstructionReadinessReport = Field(..., description="Reconstruction readiness assessment.")


class SparsePoint(BaseContract):
    """3D tie point reconstructed via multi-view triangulation."""
    id: int = Field(..., ge=0, description="3D point index.")
    xyz: List[float] = Field(..., description="[x, y, z] spatial coordinates in world frame.")
    rgb: List[int] = Field(default=[255, 255, 255], description="[r, g, b] color values (0-255).")
    reprojection_error: float = Field(default=0.0, ge=0.0, description="Mean reprojection error in pixels across tracks.")
    track_length: int = Field(default=2, ge=2, description="Number of camera views observing this 3D point.")


class SparseReconstructionResult(BaseContract):
    """Output artifacts and metrics from a Structure-from-Motion (SfM) camera pose estimation run."""
    id: str = Field(..., description="Unique result UUID.")
    status: ProcessingStatus = Field(..., description="SfM execution completion status.")
    sparse_ply_path: Optional[str] = Field(default=None, description="Path to exported sparse point cloud .ply file.")
    camera_poses: List[CameraPose] = Field(default_factory=list, description="Calibrated camera poses.")
    coverage_report: CoverageReport = Field(..., description="Spherical camera coverage and view density.")
    total_input_views: int = Field(default=0, ge=0, description="Total input images provided to SfM.")
    registered_views_count: int = Field(default=0, ge=0, description="Total cameras successfully registered.")
    registration_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of registered cameras.")
    point_cloud_size: int = Field(default=0, ge=0, description="Number of triangulated 3D tie points.")
    mean_reprojection_error: float = Field(default=0.0, ge=0.0, description="Global mean reprojection error in pixels.")
    engine_used: str = Field(default="pycolmap", description="SfM engine implementation ('pycolmap', 'opencv_sfm').")
    device_used: str = Field(default="cpu", description="Compute device ('cpu', 'cuda').")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Processing runtime in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak memory consumption during SfM in MB.")
    error_messages: List[str] = Field(default_factory=list, description="Errors or blockers encountered.")


class DensePoint(BaseContract):
    """Dense 3D surface point with estimated surface normal and RGB color."""
    xyz: List[float] = Field(..., description="[x, y, z] coordinates in metric world space.")
    normal: List[float] = Field(default=[0.0, 0.0, 1.0], description="[nx, ny, nz] unit normal vector.")
    rgb: List[int] = Field(default=[200, 200, 200], description="[r, g, b] color values (0-255).")


class MeshGeometryMetrics(BaseContract):
    """Topological and geometric metrics for reconstructed 3D surface mesh."""
    vertex_count: int = Field(default=0, ge=0, description="Total indexed polygonal vertices.")
    face_count: int = Field(default=0, ge=0, description="Total triangular polygonal faces.")
    is_watertight: bool = Field(default=False, description="Whether mesh forms a closed manifold with no boundary edges.")
    is_manifold: bool = Field(default=False, description="Whether every edge is shared by at most two faces.")
    volume: Optional[float] = Field(default=None, description="Enclosed metric volume in cubic units.")
    surface_area: Optional[float] = Field(default=None, ge=0.0, description="Total surface area in square units.")
    bounding_box_extents: Optional[List[float]] = Field(default=None, description="[dx, dy, dz] bounding box dimensions.")


class DenseReconstructionResult(BaseContract):
    """Consolidated results, metrics, and artifact paths from dense MVS and mesh reconstruction (Phase 01C.6)."""
    id: str = Field(..., description="Unique result UUID.")
    status: ProcessingStatus = Field(..., description="Dense reconstruction execution status.")
    dense_ply_path: Optional[str] = Field(default=None, description="Exported dense point cloud with normals (.ply).")
    mesh_ply_path: Optional[str] = Field(default=None, description="Exported surface mesh in PLY format.")
    mesh_obj_path: Optional[str] = Field(default=None, description="Exported surface mesh in Wavefront OBJ format.")
    mesh_glb_path: Optional[str] = Field(default=None, description="Exported surface mesh in binary glTF GLB format.")
    dense_points_count: int = Field(default=0, ge=0, description="Total fused dense 3D points.")
    sparse_points_count: int = Field(default=0, ge=0, description="Initial sparse tie points from SfM.")
    registered_views_count: int = Field(default=0, ge=0, description="Registered camera views used for stereo fusion.")
    total_input_views: int = Field(default=0, ge=0, description="Total input views.")
    geometry_metrics: Optional[MeshGeometryMetrics] = Field(default=None, description="Topological and mesh metrics.")
    meshing_method: str = Field(default="poisson", description="Surface reconstruction method ('poisson', 'delaunay', 'alpha_shape').")
    engine_used: str = Field(default="stereo_sgbm_poisson", description="Engine identifiers used in pipeline.")
    device_used: str = Field(default="cpu", description="Compute device ('cpu', 'cuda').")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total processing time in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak RAM usage during dense reconstruction.")
    error_messages: List[str] = Field(default_factory=list, description="Diagnostic blockers or failure causes.")


class TextureAtlasInfo(BaseContract):
    """Metadata describing baked UV texture atlas maps and unwrapping parameters."""
    resolution: Tuple[int, int] = Field(default=(1024, 1024), description="[width, height] resolution in pixels.")
    channels: int = Field(default=3, ge=1, le=4, description="Channel count (3 for RGB, 4 for RGBA).")
    texture_format: str = Field(default="PNG", description="Image serialization format ('PNG', 'JPEG').")
    uv_unwrapper_used: str = Field(default="blender_smart_project", description="UV unwrap algorithm used.")
    albedo_path: Optional[str] = Field(default=None, description="Path to baked diffuse / albedo texture map.")
    normal_path: Optional[str] = Field(default=None, description="Path to tangent-space normal map.")
    roughness_path: Optional[str] = Field(default=None, description="Path to PBR roughness map.")
    coverage_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of texture atlas covered by valid UV islands.")


class TexturedReconstructionResult(BaseContract):
    """Consolidated results, assets, and metrics from UV mapping and texture reconstruction (Phase 01C.7)."""
    id: str = Field(..., description="Unique textured result UUID.")
    status: ProcessingStatus = Field(..., description="Execution completion status.")
    mesh_glb_path: Optional[str] = Field(default=None, description="Path to textured binary glTF asset.")
    mesh_obj_path: Optional[str] = Field(default=None, description="Path to textured Wavefront OBJ mesh.")
    mesh_mtl_path: Optional[str] = Field(default=None, description="Path to Wavefront MTL material definition.")
    blend_path: Optional[str] = Field(default=None, description="Path to native Blender 4.2 .blend scene.")
    texture_atlas: Optional[TextureAtlasInfo] = Field(default=None, description="Baked texture atlas details.")
    provenance: Optional[ProvenanceBreakdown] = Field(default=None, description="Detailed surface origin breakdown.")
    geometry_metrics: Optional[MeshGeometryMetrics] = Field(default=None, description="Underlying mesh geometry metrics.")
    registered_views_count: int = Field(default=0, ge=0, description="Total registered camera views used.")
    total_input_views: int = Field(default=0, ge=0, description="Total input views available.")
    engine_used: str = Field(default="blender_uv_multiview_blend", description="Texturing engine identifier.")
    device_used: str = Field(default="cpu", description="Compute device ('cpu', 'cuda').")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total processing wall time in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak resident memory in MB.")
    error_messages: List[str] = Field(default_factory=list, description="Diagnostic errors or blockers.")


class VideoMetadata(BaseContract):
    """Metadata describing a recorded video stream and its encoding parameters."""
    video_id: str = Field(..., description="Unique video asset identifier.")
    filename: str = Field(..., description="Original video filename.")
    filepath: str = Field(..., description="Absolute or relative path to video file.")
    duration_seconds: float = Field(..., ge=0.0, description="Total video duration in seconds.")
    frame_count: int = Field(..., ge=0, description="Total number of frames in container.")
    fps: float = Field(..., ge=0.0, description="Frames per second playback rate.")
    resolution: Tuple[int, int] = Field(..., description="[width, height] frame dimensions in pixels.")
    codec: str = Field(default="unknown", description="Video compression codec fourcc.")
    file_size_bytes: int = Field(default=0, ge=0, description="Filesize in bytes.")


class KeyframeInfo(BaseContract):
    """Metadata for an individual video frame evaluated for 3D reconstruction."""
    keyframe_id: str = Field(..., description="Unique keyframe identifier.")
    video_id: str = Field(..., description="Parent video identifier.")
    frame_index: int = Field(..., ge=0, description="Zero-based frame sequence number in video.")
    timestamp_seconds: float = Field(..., ge=0.0, description="Timecode offset in seconds.")
    sharpness_score: float = Field(default=0.0, ge=0.0, description="Modified Laplacian variance sharpness score.")
    exposure_score: float = Field(default=128.0, ge=0.0, description="Mean frame luminance [0.0, 255.0].")
    parallax_score: float = Field(default=0.0, ge=0.0, description="Estimated pixel motion displacement from previous keyframe.")
    filepath: str = Field(..., description="Path to extracted JPEG/PNG image on disk.")
    is_selected: bool = Field(default=True, description="Whether this frame was accepted as a reconstruction keyframe.")
    rejection_reason: Optional[str] = Field(default=None, description="Reason if frame was rejected (e.g. 'motion_blur', 'redundant_parallax').")


class VideoReconstructionResult(BaseContract):
    """Consolidated results, assets, and diagnostic metrics from Video-to-3D Reconstruction (Phase 01D)."""
    id: str = Field(..., description="Unique video reconstruction job UUID.")
    status: ProcessingStatus = Field(..., description="Overall execution completion status.")
    source_videos: List[VideoMetadata] = Field(default_factory=list, description="Metadata for input video files.")
    total_extracted_frames: int = Field(default=0, ge=0, description="Total raw video frames parsed across all videos.")
    selected_keyframes_count: int = Field(default=0, ge=0, description="Total keyframes accepted for 3D reconstruction.")
    keyframes: List[KeyframeInfo] = Field(default_factory=list, description="Detailed records for extracted/selected keyframes.")
    tracking_result: Optional[TrackingResult] = Field(default=None, description="Target object temporal tracking trajectory.")
    textured_reconstruction: Optional[TexturedReconstructionResult] = Field(default=None, description="Downstream photogrammetry texturing result.")
    mesh_glb_path: Optional[str] = Field(default=None, description="Path to final textured glTF/GLB asset.")
    mesh_obj_path: Optional[str] = Field(default=None, description="Path to final Wavefront OBJ asset.")
    blend_path: Optional[str] = Field(default=None, description="Path to verified Blender .blend file.")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total end-to-end processing time in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak resident memory in MB.")
    error_messages: List[str] = Field(default_factory=list, description="Diagnostic failure reasons.")
    actionable_guidance: List[str] = Field(default_factory=list, description="Prescriptive capture advice if video capture was deficient.")


class HybridAlignmentMetrics(BaseContract):
    """Spatial alignment metrics between photogrammetric mesh and neural generative prior."""
    icp_residual_error: float = Field(default=0.0, ge=0.0, description="Root-mean-square residual error after ICP registration.")
    scale_factor: float = Field(default=1.0, gt=0.0, description="Estimated isotropic scaling factor aligning prior to metric frame.")
    rotation_matrix: List[List[float]] = Field(default_factory=lambda: [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], description="3x3 rotation matrix.")
    translation_vector: List[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], description="3D translation vector.")
    is_compatible: bool = Field(default=True, description="Whether the neural prior shape is topologically compatible with observed evidence.")
    compatibility_rejection_reason: Optional[str] = Field(default=None, description="Reason if generative prior was rejected.")


class GeometryComparisonMetrics(BaseContract):
    """Quantitative before-and-after geometry comparison metrics between photogrammetry and hybrid mesh."""
    before_vertex_count: int = Field(..., ge=0, description="Vertex count of original photogrammetric mesh.")
    after_vertex_count: int = Field(..., ge=0, description="Vertex count of completed hybrid mesh.")
    before_face_count: int = Field(..., ge=0, description="Face count of original photogrammetric mesh.")
    after_face_count: int = Field(..., ge=0, description="Face count of completed hybrid mesh.")
    surface_area_increase_pct: float = Field(default=0.0, ge=0.0, description="Percentage increase in surface area from completing unobserved regions.")
    observed_surface_chamfer_error: float = Field(default=0.0, ge=0.0, description="Chamfer distance on observed surface (must be ~0.0 preserving physical geometry).")
    completed_surface_area: float = Field(default=0.0, ge=0.0, description="Total surface area (m^2 or units^2) completed by neural generative prior.")


class HybridReconstructionResult(BaseContract):
    """Consolidated results, assets, and provenance metrics from Hybrid AI Reconstruction (Phase 01E)."""
    id: str = Field(..., description="Unique hybrid reconstruction job UUID.")
    status: ProcessingStatus = Field(..., description="Execution status.")
    generative_prior_engine: str = Field(default="triposr_v1", description="Neural prior engine identifier.")
    user_consent_granted: bool = Field(default=True, description="Whether user explicitly consented to approximate AI geometry completion.")
    alignment_metrics: Optional[HybridAlignmentMetrics] = Field(default=None, description="Spatial alignment and registration metrics.")
    comparison_metrics: Optional[GeometryComparisonMetrics] = Field(default=None, description="Before-and-after geometry comparison metrics.")
    provenance: Optional[ProvenanceBreakdown] = Field(default=None, description="Surface provenance breakdown distinguishing observed from AI-estimated.")
    mesh_glb_path: Optional[str] = Field(default=None, description="Path to completed textured glTF/GLB asset.")
    mesh_obj_path: Optional[str] = Field(default=None, description="Path to completed Wavefront OBJ asset.")
    blend_path: Optional[str] = Field(default=None, description="Path to verified Blender .blend file.")
    provenance_render_path: Optional[str] = Field(default=None, description="Path to color-coded surface provenance visualization render.")
    preview_render_path: Optional[str] = Field(default=None, description="Path to Blender textured preview render.")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total execution wall time in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak resident memory in MB.")
    error_messages: List[str] = Field(default_factory=list, description="Diagnostic error messages.")
    actionable_guidance: List[str] = Field(default_factory=list, description="Actionable recommendations for capture improvements.")


class MeshTopologyReport(BaseContract):
    """Diagnostic audit report for mesh topological health, manifoldness, and defects (Phase 01F)."""
    is_watertight: bool = Field(..., description="Whether the surface is mathematically watertight (closed manifold).")
    is_manifold: bool = Field(..., description="Whether every edge is shared by at most 2 faces and vertex fans are simple.")
    non_manifold_edge_count: int = Field(default=0, ge=0, description="Number of edges shared by > 2 faces.")
    non_manifold_vertex_count: int = Field(default=0, ge=0, description="Number of non-manifold vertices.")
    boundary_edge_count: int = Field(default=0, ge=0, description="Number of boundary edges (edges with exactly 1 face).")
    hole_count: int = Field(default=0, ge=0, description="Number of independent boundary loops / open holes.")
    self_intersection_count: int = Field(default=0, ge=0, description="Number of intersecting face pairs.")
    degenerate_face_count: int = Field(default=0, ge=0, description="Number of zero-area or collinear degenerate faces.")
    euler_characteristic: int = Field(default=2, description="Euler characteristic (V - E + F).")


class LODLevelInfo(BaseContract):
    """Metadata describing a specific Level of Detail (LOD) decimated mesh asset."""
    lod_level: int = Field(..., ge=0, description="Level of detail index (0 = raw/master, 1 = high, 2 = medium, 3 = low, 4 = proxy).")
    target_ratio: float = Field(..., ge=0.0, le=1.0, description="Target polygon ratio relative to LOD0.")
    vertex_count: int = Field(..., ge=0, description="Vertex count of this LOD mesh.")
    face_count: int = Field(..., ge=0, description="Face count of this LOD mesh.")
    mesh_path: str = Field(..., description="File path to the exported LOD mesh asset (.glb or .obj).")
    geometric_error_chamfer: float = Field(default=0.0, ge=0.0, description="One-sided Chamfer error relative to master LOD0 mesh.")


class PBRMaterialSet(BaseContract):
    """Complete Physically Based Rendering (PBR) texture map set and evidentiary provenance."""
    albedo_path: Optional[str] = Field(default=None, description="Path to base color / diffuse reflectance map.")
    normal_path: Optional[str] = Field(default=None, description="Path to tangent-space normal map.")
    roughness_path: Optional[str] = Field(default=None, description="Path to microfacet roughness map.")
    metallic_path: Optional[str] = Field(default=None, description="Path to metalness map.")
    ambient_occlusion_path: Optional[str] = Field(default=None, description="Path to baked ambient occlusion map.")
    provenance_map_path: Optional[str] = Field(default=None, description="Path to evidentiary provenance mask map.")
    observed_texture_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Percentage of surface covered by direct photographic evidence.")
    estimated_texture_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Percentage of surface with AI-estimated or inpainted materials.")


class AssetOptimizationResult(BaseContract):
    """Consolidated result of mesh topology repair, multi-LOD decimation, and PBR material baking (Phase 01F)."""
    id: str = Field(..., description="Unique asset optimization job UUID.")
    status: ProcessingStatus = Field(..., description="Execution completion status.")
    input_mesh_path: str = Field(..., description="Path to original input mesh asset.")
    initial_topology: MeshTopologyReport = Field(..., description="Topological audit report prior to remediation.")
    repaired_topology: MeshTopologyReport = Field(..., description="Topological audit report following manifold repair.")
    lods: List[LODLevelInfo] = Field(default_factory=list, description="Generated multi-LOD hierarchy assets.")
    pbr_materials: Optional[PBRMaterialSet] = Field(default=None, description="Baked PBR material maps and provenance.")
    excessive_ai_completion_flagged: bool = Field(default=False, description="Flag indicating if the mesh contains excessive AI-synthesized geometry (>70%).")
    blend_path: Optional[str] = Field(default=None, description="Path to verified native Blender .blend scene.")
    preview_render_path: Optional[str] = Field(default=None, description="Path to Blender viewport render.")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total optimization wall clock time.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak resident memory in MB.")
    error_messages: List[str] = Field(default_factory=list, description="Error messages if execution failed.")
    actionable_guidance: List[str] = Field(default_factory=list, description="Prescriptive guidance for asset quality improvement.")


class AccuracyMetricSet(BaseContract):
    """Rigorous 3D geometric accuracy metrics evaluated against verified ground-truth reference geometry (Phase 01G)."""
    symmetric_chamfer_distance: float = Field(..., ge=0.0, description="Symmetric point-to-point Chamfer distance.")
    hausdorff_distance_95: float = Field(..., ge=0.0, description="95th percentile two-sided Hausdorff distance.")
    precision_tau: Dict[str, float] = Field(default_factory=dict, description="Surface precision at distance thresholds (e.g. '1mm', '2mm', '5mm').")
    recall_completeness_tau: Dict[str, float] = Field(default_factory=dict, description="Surface recall/completeness at distance thresholds.")
    f_score_tau: Dict[str, float] = Field(default_factory=dict, description="Harmonic mean F-score at distance thresholds.")
    dimensional_error_x: float = Field(default=0.0, ge=0.0, description="Absolute bounding error along X axis (mm or metric units).")
    dimensional_error_y: float = Field(default=0.0, ge=0.0, description="Absolute bounding error along Y axis.")
    dimensional_error_z: float = Field(default=0.0, ge=0.0, description="Absolute bounding error along Z axis.")
    dimensional_error_diag_pct: float = Field(default=0.0, ge=0.0, description="Percentage error on 3D bounding diagonal.")


class PhotometricMetricSet(BaseContract):
    """2D multi-view photometric similarity and silhouette consistency metrics."""
    silhouette_iou: float = Field(default=0.0, ge=0.0, le=1.0, description="Mean silhouette Intersection-over-Union against held-out masks.")
    psnr: float = Field(default=0.0, ge=0.0, description="Peak Signal-to-Noise Ratio (dB) on held-out camera projections.")
    ssim: float = Field(default=0.0, ge=0.0, le=1.0, description="Structural Similarity Index on held-out views.")
    texture_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Photographic texture coverage percentage.")


class ReconstructionModeBenchmarkResult(BaseContract):
    """Comparative benchmarking record for a single reconstruction modality against ground truth."""
    mode: str = Field(..., description="Reconstruction mode (e.g. 'single_image_ai', 'multiview_photogrammetry', 'video_to_3d', 'hybrid_ai', 'optimized_asset').")
    dataset_name: str = Field(..., description="Evaluation dataset identifier.")
    ground_truth_source: str = Field(..., description="Origin of reference geometry (e.g. 'calibrated_dice_cad', 'wfl2403_blueprint_cad', 'lidar_scan').")
    vertex_count: int = Field(..., ge=0, description="Final vertex count.")
    face_count: int = Field(..., ge=0, description="Final face count.")
    geometric_accuracy: AccuracyMetricSet = Field(..., description="Geometric accuracy metrics.")
    photometric_fidelity: PhotometricMetricSet = Field(..., description="Photometric and silhouette consistency metrics.")
    observed_chamfer: float = Field(default=0.0, ge=0.0, description="Chamfer distance specifically over verified observed surface regions.")
    ai_estimated_chamfer: float = Field(default=0.0, ge=0.0, description="Chamfer distance specifically over AI-estimated surface regions.")
    execution_time_seconds: float = Field(default=0.0, ge=0.0, description="End-to-end execution wall time in seconds.")
    peak_ram_mb: float = Field(default=0.0, ge=0.0, description="Peak resident memory in MB.")
    device_used: str = Field(default="cpu", description="Actual compute device utilized ('cpu' or 'cuda').")
    blender_verified: bool = Field(default=True, description="Whether asset passed headless Blender 4.2 LTS ingestion.")
    export_path: Optional[str] = Field(default=None, description="Path to generated 3D asset file.")


class AccuracyBenchmarkReport(BaseContract):
    """Consolidated master accuracy benchmark report comparing all reconstruction modes (Phase 01G)."""
    id: str = Field(..., description="Unique benchmark execution UUID.")
    status: ProcessingStatus = Field(..., description="Overall benchmark completion status.")
    results: List[ReconstructionModeBenchmarkResult] = Field(default_factory=list, description="Per-mode benchmarking records.")
    failure_cases: List[Dict[str, Any]] = Field(default_factory=list, description="Explicit documentation of failure modes and boundaries.")
    summary_tables: Dict[str, Any] = Field(default_factory=dict, description="Aggregated comparative accuracy statistics.")
    execution_duration_seconds: float = Field(default=0.0, ge=0.0, description="Total benchmarking duration in seconds.")
    memory_peak_mb: float = Field(default=0.0, ge=0.0, description="Peak memory across all runs.")


# =============================================================================
# Phase 12 — Advanced Intelligent Features Contracts
# =============================================================================

class DisambiguatedInstance(BaseContract):
    """Separated physical object instance detected across evidence frames."""
    instance_id: str = Field(..., description="Unique instance identifier within project scene.")
    label: str = Field(..., description="Identified object class name.")
    category: ObjectCategory = Field(default=ObjectCategory.UNKNOWN, description="Semantic object classification.")
    bounding_box_2d: Tuple[float, float, float, float] = Field(..., description="Primary reference normalized bbox (ymin, xmin, ymax, xmax).")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score.")
    evidence_ids: List[str] = Field(default_factory=list, description="Evidence files containing this instance.")
    cross_view_bboxes: Dict[str, Tuple[float, float, float, float]] = Field(default_factory=dict, description="Mapped bbox per evidence frame.")
    mask_storage_path: Optional[str] = Field(default=None, description="Storage key for isolated foreground mask.")
    spatial_isolation_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Degree of spatial separation from neighboring clutter.")
    is_primary_target: bool = Field(default=False, description="Whether designated as default reconstruction target.")


class MultiObjectDisambiguationReport(BaseContract):
    """Result of multi-object detection, instance separation, and cross-view tracking."""
    id: str = Field(..., description="Unique disambiguation report UUID.")
    project_id: str = Field(..., description="Parent project identifier.")
    total_instances_found: int = Field(default=0, ge=0, description="Number of distinct physical instances separated.")
    instances: List[DisambiguatedInstance] = Field(default_factory=list, description="Catalog of separated instances.")
    scene_complexity: str = Field(default="simple", description="'isolated', 'moderate_clutter', 'severe_occlusion'.")
    cross_view_consistency_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Overall tracking stability across viewpoints.")


class PhysicalTraitAuditReport(BaseContract):
    """Detection of challenging physical traits (reflective, transparent, flexible, moving)."""
    id: str = Field(..., description="Unique trait audit UUID.")
    evidence_id: Optional[str] = Field(default=None, description="Specific evidence file audited (or None for project-level).")
    is_reflective: bool = Field(default=False, description="Whether object exhibits strong specular/metallic reflection.")
    reflectivity_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Normalized specular reflection score.")
    is_transparent: bool = Field(default=False, description="Whether object is transparent, translucent, or refractive.")
    transparency_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Normalized transparency score.")
    is_flexible_or_moving: bool = Field(default=False, description="Whether object has moved or deformed across capture sequence.")
    non_rigid_motion_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Residual epipolar variance / deformation score.")
    processing_strategy: str = Field(default="standard", description="Adaptive reconstruction strategy to deploy.")
    capture_warnings: List[str] = Field(default_factory=list, description="Actionable warnings regarding difficult material traits.")
    recommended_interventions: List[str] = Field(default_factory=list, description="User guidance to improve physical capture suitability.")


class MaterialConfidenceSet(BaseContract):
    """PBR material estimates with explicit evidence-based confidence and uncertainty intervals."""
    roughness_mean: float = Field(default=0.5, ge=0.0, le=1.0, description="Estimated microfacet roughness.")
    roughness_uncertainty: float = Field(default=0.1, ge=0.0, le=1.0, description="Uncertainty range (± delta).")
    roughness_confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="Estimation confidence score.")
    metallic_mean: float = Field(default=0.0, ge=0.0, le=1.0, description="Estimated metalness.")
    metallic_uncertainty: float = Field(default=0.1, ge=0.0, le=1.0, description="Uncertainty range (± delta).")
    metallic_confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="Estimation confidence score.")
    specular_spike_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of surface demonstrating directional specular spikes.")
    is_user_corrected: bool = Field(default=False, description="Whether parameters were overridden by user correction.")
    user_overrides: Dict[str, float] = Field(default_factory=dict, description="Active user-corrected material overrides.")


class MaterialCorrectionRequest(BaseContract):
    """User-supplied overrides for PBR material properties."""
    roughness_override: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="User-specified roughness [0.0 - 1.0].")
    metallic_override: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="User-specified metalness [0.0 - 1.0].")
    normal_strength_override: Optional[float] = Field(default=None, ge=0.1, le=5.0, description="User-specified normal map relief strength.")
    ao_strength_override: Optional[float] = Field(default=None, ge=0.0, le=2.0, description="User-specified ambient occlusion multiplier.")


class RecaptureRecommendationItem(BaseContract):
    """Specific directional camera recommendation to capture unobserved geometry."""
    direction_label: str = Field(..., description="e.g. 'Underside / Base', 'Top Aperture', 'Obscured Handle Cavity'.")
    azimuth_degrees: float = Field(..., description="Recommended horizontal viewing angle [0, 360).")
    elevation_degrees: float = Field(..., description="Recommended vertical viewing angle [-90, +90].")
    recommended_shots: int = Field(default=3, ge=1, description="Recommended number of supplementary photographs.")
    actionable_tip: str = Field(..., description="Prescriptive instructions for physical camera placement.")


class MissingSurfaceReport(BaseContract):
    """Analysis of unobserved, occluded, or missing surface regions on reconstructed 3D mesh."""
    id: str = Field(..., description="Unique coverage report UUID.")
    asset_id: str = Field(..., description="Reconstructed 3D asset identifier.")
    total_surface_area_cm2: float = Field(default=0.0, ge=0.0, description="Total mesh surface area in cm².")
    observed_surface_area_cm2: float = Field(default=0.0, ge=0.0, description="Area visible to calibrated cameras.")
    unobserved_surface_area_cm2: float = Field(default=0.0, ge=0.0, description="Area with zero or grazing camera visibility.")
    unobserved_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of unobserved surface geometry.")
    occluded_regions_count: int = Field(default=0, ge=0, description="Number of distinct unobserved surface clusters.")
    recommendations: List[RecaptureRecommendationItem] = Field(default_factory=list, description="Targeted recapture guidance.")
    selective_refinement_eligible: bool = Field(default=True, description="Whether mesh can be refined selectively without full re-run.")
    camera_source: Optional[str] = Field(
        default="SYNTHETIC_ORBITAL",
        description="Origin of camera positions used for visibility analysis ('CALIBRATED_SFM' or 'SYNTHETIC_ORBITAL').",
    )


class HarmonizedHybridReport(BaseContract):
    """Validation report for hybrid alignment, surface visibility, and per-facet provenance."""
    sim3_alignment_scale: float = Field(default=1.0, gt=0.0, description="Sim(3) spatial scale factor.")
    alignment_residual_rmse: float = Field(default=0.0, ge=0.0, description="Root-mean-square alignment residual.")
    alignment_validated: bool = Field(default=True, description="Whether alignment error is within safe geometric bounds.")
    observed_facets_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Percentage of facets directly supported by multi-view rays.")
    interpolated_facets_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Percentage of facets locally interpolated between observed tracks.")
    ai_completed_facets_pct: float = Field(default=0.0, ge=0.0, le=100.0, description="Percentage of facets generated by neural prior completion.")
    mean_geometric_uncertainty: float = Field(default=0.0, ge=0.0, le=1.0, description="Average surface uncertainty score.")







