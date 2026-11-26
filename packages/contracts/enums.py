"""
packages/contracts/types.py

Defines core enumerations and literal types for ObjectForge AI.
All data models and modular engine interfaces reference these standard types.
"""

from enum import Enum


class ContractVersion(str, Enum):
    V1_0 = "1.0.0"


class InputModality(str, Enum):
    SINGLE_IMAGE = "single_image"
    MULTI_IMAGE = "multi_image"
    SINGLE_VIDEO = "single_video"
    MULTI_VIDEO = "multi_video"
    COMBINED = "combined_image_video"
    LIVE_CAMERA = "live_camera"


class ImageFormat(str, Enum):
    JPEG = "jpeg"
    JPG = "jpg"
    PNG = "png"
    WEBP = "webp"
    TIFF = "tiff"
    HEIC = "heic"
    HEIF = "heif"
    RAW = "raw"
    DNG = "dng"


class VideoFormat(str, Enum):
    MP4 = "mp4"
    MOV = "mov"
    WEBM = "webm"
    AVI = "avi"
    MKV = "mkv"


class OutputFormat(str, Enum):
    GLB = "glb"
    GLTF = "gltf"
    OBJ = "obj"
    FBX = "fbx"
    STL = "stl"
    PLY = "ply"
    BLEND = "blend"
    USD = "usd"
    USDZ = "usdz"


class ReconstructionMode(str, Enum):
    QUICK_AI = "quick_ai_generation"
    ACCURATE_SCAN = "accurate_object_scan"
    HYBRID_PRO = "hybrid_professional"


class CaptureQualityProfile(str, Enum):
    QUICK = "quick"
    STANDARD = "standard"
    PROFESSIONAL = "professional"


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_REVIEW = "needs_review"


class GeometryProvenance(str, Enum):
    EVIDENCE_OBSERVED = "evidence_observed"
    SURFACE_INTERPOLATED = "surface_interpolated"
    AI_ESTIMATED = "ai_estimated"
    SYNTHETIC_FILL = "synthetic_fill"


class ObjectCategory(str, Enum):
    ELECTRONICS = "electronics"
    FURNITURE = "furniture"
    TOOLS = "tools"
    VEHICLES = "vehicles"
    FOOTWEAR = "footwear"
    APPAREL = "apparel"
    HOUSEHOLD = "household"
    TOYS_COLLECTIBLES = "toys_collectibles"
    INDUSTRIAL_PARTS = "industrial_parts"
    ORGANIC_FOOD = "organic_food"
    UNKNOWN = "unknown_open_vocabulary"


class MaterialType(str, Enum):
    MATTE_PLASTIC = "matte_plastic"
    GLOSSY_PLASTIC = "glossy_plastic"
    METALLIC_POLISHED = "metallic_polished"
    METALLIC_BRUSHED = "metallic_brushed"
    METALLIC_MATTE = "metallic_matte"
    GLASS_TRANSPARENT = "glass_transparent"
    GLASS_FROSTED = "glass_frosted"
    WOOD_FINISHED = "wood_finished"
    WOOD_RAW = "wood_raw"
    LEATHER = "leather"
    FABRIC = "fabric"
    RUBBER = "rubber"
    CERAMIC = "ceramic"
    UNKNOWN = "unknown_uncalibrated"


class SurfaceFinish(str, Enum):
    SMOOTH = "smooth"
    ROUGH = "rough"
    TEXTURED = "textured"
    KNURLED = "knurled"
    FACETED = "faceted"
    PERFORATED = "perforated"
    COMPOSITE = "composite"


class SymmetryType(str, Enum):
    RADIAL_CYLINDRICAL = "radial_cylindrical"
    BILATERAL = "bilateral"
    ROTATIONAL_DISCRETE = "rotational_discrete"
    SPHERICAL = "spherical"
    ASYMMETRICAL = "asymmetrical"
    UNKNOWN = "unknown"


class QualityRating(str, Enum):
    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    ACCEPTABLE = "ACCEPTABLE"
    DEFECTIVE_UNDERDENSE = "DEFECTIVE_UNDERDENSE"
    DEFECTIVE_OVERDENSE = "DEFECTIVE_OVERDENSE"
    POOR_ALIGNMENT = "POOR_ALIGNMENT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ProvenanceSource(str, Enum):
    DIRECTLY_OBSERVED = "directly_observed"
    MODEL_ESTIMATED = "model_estimated"
    HEURISTIC_ESTIMATE = "heuristic_estimate"
    USER_PROVIDED = "user_provided"
    UNKNOWN = "unknown"


class DetectionMethod(str, Enum):
    STANDARD_YOLO = "standard_yolo"
    OPEN_VOCABULARY = "open_vocabulary"
    SALIENT_PROPOSAL = "salient_proposal"
    MANUAL_SELECTION = "manual_selection"


class ComponentDetectionStatus(str, Enum):
    DETECTED = "detected"
    CANDIDATE_UNVERIFIED = "candidate_unverified"
    UNSUPPORTED = "unsupported"
    USER_CONFIRMED = "user_confirmed"


class SelectionMode(str, Enum):
    AUTOMATIC_SUGGESTION = "automatic_suggestion"
    USER_SELECTED = "user_selected"
    MANUAL_BOUNDING_BOX = "manual_bounding_box"


class ProvenanceLabelSource(str, Enum):
    NEURAL_DETECTION = "neural_detection"
    USER_SUPPLIED_LABEL = "user_supplied_label"
    SALIENCY_PROPOSAL = "saliency_proposal"
    MANUAL_SELECTION = "manual_selection"
    UNKNOWN_CLASSIFICATION = "unknown_classification"


class SegmentationPromptType(str, Enum):
    BOUNDING_BOX = "bounding_box"
    POSITIVE_POINT = "positive_point"
    NEGATIVE_POINT = "negative_point"
    COMBINED = "combined"
    POLYGON = "polygon"
    BRUSH = "brush"


class MaskOperationType(str, Enum):
    INITIAL_PREDICTION = "initial_prediction"
    ADD_REGION = "add_region"
    REMOVE_REGION = "remove_region"
    POINT_REFINE = "point_refine"
    BOX_ADJUST = "box_adjust"
    HOLE_FILL = "hole_fill"
    NOISE_FILTER = "noise_filter"
    ALPHA_MATTE = "alpha_matte"
    MANUAL_BRUSH = "manual_brush"
    RESET = "reset"
    UNDO = "undo"
    REDO = "redo"


class SegmentationStatus(str, Enum):
    SUCCESS = "SUCCESS"
    SUCCESS_WITH_WARNINGS = "SUCCESS_WITH_WARNINGS"
    NEEDS_USER_CORRECTION = "NEEDS_USER_CORRECTION"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    TARGET_NOT_FOUND = "TARGET_NOT_FOUND"
    AMBIGUOUS_TARGET = "AMBIGUOUS_TARGET"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    PROCESSING_FAILED = "PROCESSING_FAILED"


class ReconstructionDownstreamAction(str, Enum):
    USE_ORIGINAL_IMAGE_AND_MASK = "USE_ORIGINAL_IMAGE_AND_MASK"
    USE_MASK_ONLY_DENSE_MVS = "USE_MASK_ONLY_DENSE_MVS"
    USE_MASK_TEXTURE_PROJECTION = "USE_MASK_TEXTURE_PROJECTION"
    RETAIN_BACKGROUND_FOR_REGISTRATION = "RETAIN_BACKGROUND_FOR_REGISTRATION"
    REQUEST_MASK_CORRECTION = "REQUEST_MASK_CORRECTION"
    REQUEST_ADDITIONAL_EVIDENCE = "REQUEST_ADDITIONAL_EVIDENCE"
    EXCLUDE_FROM_RECONSTRUCTION = "EXCLUDE_FROM_RECONSTRUCTION"


class ReadinessStatus(str, Enum):
    READY_FOR_RECONSTRUCTION = "READY_FOR_RECONSTRUCTION"
    ATTEMPT_REGISTRATION = "ATTEMPT_REGISTRATION"
    APPROXIMATE_GENERATION_ONLY = "APPROXIMATE_GENERATION_ONLY"
    NEEDS_ADDITIONAL_EVIDENCE = "NEEDS_ADDITIONAL_EVIDENCE"
    NEEDS_USER_CURATION = "NEEDS_USER_CURATION"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ReconstructionReadinessMode(str, Enum):
    SINGLE_VIEW_NEURAL = "SINGLE_VIEW_NEURAL"
    MULTI_VIEW_PHOTOGRAMMETRY = "MULTI_VIEW_PHOTOGRAMMETRY"
    HYBRID_NEURAL_FUSION = "HYBRID_NEURAL_FUSION"
    UNSUPPORTED = "UNSUPPORTED"


class DefectSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

