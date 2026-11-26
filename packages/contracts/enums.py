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
