# ObjectForge AI — Versioned Vision Data Contracts
## Formal Pydantic v2 Schema Specification and JSON Serialization

**Contract Version:** 1.0.0  
**Package:** `packages.contracts`  
**Date:** 2026-11-26  
**Status:** Approved & Enforced  

---

### 1. Overview

Phase 01C.2 enriches the ObjectForge AI typed domain contract layer to formally support:
- Localized 2D detections (`ObjectDetection`).
- Directly measured photometric characteristics (`ObjectCharacteristics` and `ObjectCharacteristicItem`).
- Physical sub-component decomposition (`ObjectComponent`).
- Optical material priors (`MaterialEstimate`).
- Target selection states (`TargetSelection`).
- End-to-end vision inference packages (`VisionInferenceResult`).

All contracts subclass `BaseContract` enforcing semantic versioning (`1.0.0`), Pydantic v2 `ConfigDict(populate_by_name=True)`, and strict type validation.

---

### 2. Core Vision Contract Definitions

#### 2.1 `ObjectDetection` (Version 1.0.0)
```python
class ObjectDetection(BaseContract):
    id: str                                                 # UUID
    evidence_id: str                                        # Parent evidence UUID
    label: str                                              # Predicted object name
    category: ObjectCategory = ObjectCategory.UNKNOWN       # Broad category enum
    confidence: float                                       # [0.0, 1.0]
    bounding_box_2d: Tuple[float, float, float, float]      # (ymin, xmin, ymax, xmax) in [0.0, 1.0]
    pixel_bounding_box: Optional[Tuple[int, int, int, int]] # (ymin, xmin, ymax, xmax) in pixels
    is_target: bool = False
    is_user_confirmed: bool = False
    detection_method: DetectionMethod                       # STANDARD_YOLO, OPEN_VOCABULARY, SALIENT_PROPOSAL, MANUAL_SELECTION
    source_type: ProvenanceSource = ProvenanceSource.MODEL_ESTIMATED
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    warnings: List[str] = []
```

#### 2.2 `ObjectCharacteristics` (Version 1.0.0)
```python
class ObjectCharacteristics(BaseContract):
    dominant_colors_rgb: List[Tuple[int, int, int]]
    dominant_colors_hex: List[str]
    brightness_mean: float                  # [0.0, 1.0]
    saturation_mean: float                  # [0.0, 1.0]
    edge_density: float                     # [0.0, 1.0]
    aspect_ratio: float                     # Width / Height
    highlight_ratio: float                  # [0.0, 1.0]
    background_contamination_risk: str      # 'low', 'medium', 'high'
    itemized_properties: List[ObjectCharacteristicItem]
```

#### 2.3 `TargetSelection` (Version 1.0.0)
```python
class TargetSelection(BaseContract):
    selected_detection_id: Optional[str] = None
    manual_bounding_box_2d: Optional[Tuple[float, float, float, float]] = None
    user_label: Optional[str] = None
    user_category: Optional[ObjectCategory] = None
    selection_mode: SelectionMode           # AUTOMATIC_SUGGESTION, USER_SELECTED, MANUAL_BOUNDING_BOX
    is_reversible: bool = True
```

#### 2.4 `VisionInferenceResult` (Version 1.0.0)
```python
class VisionInferenceResult(BaseContract):
    id: str
    evidence_id: str
    image_uri: str
    image_width: int
    image_height: int
    detections: List[ObjectDetection]
    target_detection: Optional[ObjectDetection]
    target_selection: Optional[TargetSelection]
    object_analysis: Optional[ObjectAnalysis]
    capture_recommendations: List[CaptureRecommendation]
    device_used: str                        # 'cpu' or 'cuda'
    model_name: str
    model_version: str
    processing_duration_seconds: float
    warnings: List[str]
    errors: List[str]
```

---

### 3. Exported JSON Schemas

All 22 project contract schemas are compiled into `artifacts/contracts_schemas/` via `packages.contracts.schema_export`:
- `artifacts/contracts_schemas/contracts_manifest.json`
- `artifacts/contracts_schemas/ObjectDetection.schema.json`
- `artifacts/contracts_schemas/ObjectAnalysis.schema.json`
- `artifacts/contracts_schemas/ObjectCharacteristics.schema.json`
- `artifacts/contracts_schemas/ObjectCharacteristicItem.schema.json`
- `artifacts/contracts_schemas/TargetSelection.schema.json`
- `artifacts/contracts_schemas/VisionInferenceResult.schema.json`
