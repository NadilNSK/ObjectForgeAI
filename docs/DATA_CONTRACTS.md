# ObjectForge AI — Versioned Data Contracts Specification
## Pydantic v2 Contract Schema, Provenance Modeling, and Interface Architecture

**Document Version:** 1.0.0 (Contract Schema v1.0.0)  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Implementation Package:** `packages/contracts/`  

---

## 1. Overview & Architectural Goals

The `packages/contracts/` package serves as the **single source of truth** across the entire ObjectForge AI monorepo. It establishes strict, versioned, runtime-validated typed schemas connecting the web frontend (TypeScript via JSON Schema), FastAPI backend gateway, Celery background workers, and AI reconstruction adapters.

### Core Contract Principles
1. **Pydantic v2 Performance & Strictness:** Powered by Rust-based validation core with `ConfigDict(populate_by_name=True)`.
2. **Explicit Uncertainty & Provenance:** Every model prediction (materials, components, geometry) carries an explicit confidence score $[0.0, 1.0]$ and provenance attribution (`EVIDENCE_OBSERVED`, `SURFACE_INTERPOLATED`, `AI_ESTIMATED`).
3. **Immutable Semantic Versioning:** All contracts subclass `BaseContract` enforcing `contract_version: ContractVersion = "1.0.0"`.

---

## 2. Inventory of the 18 Versioned Data Contracts

| Contract Model | Purpose & Domain | Key Fields |
| :--- | :--- | :--- |
| **`EvidenceItem`** | Single photographic or video input item | `id`, `uri`, `filename`, `modality`, `format`, `width`, `height`, `file_size_bytes`, `checksum_sha256`, `exif_metadata`, `is_primary_reference` |
| **`EvidenceCollection`** | Bundle of evidence for a project | `id`, `project_id`, `items`, `primary_reference_id`, `capture_profile`, `total_size_bytes`, `is_validated` |
| **`ObjectDetection`** | 2D bounding box and candidate label | `id`, `evidence_id`, `label`, `category`, `confidence`, `bounding_box_2d`, `is_target`, `is_user_confirmed` |
| **`ObjectComponent`** | Identifiable physical sub-part | `id`, `name`, `description`, `confidence`, `is_required_for_completeness`, `visible_in_evidence_ids` |
| **`MaterialEstimate`** | Optical and PBR surface parameters | `primary_material`, `surface_finish`, `estimated_roughness`, `estimated_metallic`, `is_transparent`, `is_reflective`, `confidence`, `uncertainty_notes` |
| **`ObjectAnalysis`** | Deep structural and optical breakdown | `id`, `target_detection_id`, `detected_category`, `detailed_description`, `symmetry`, `components`, `material_estimate`, `geometric_complexity_score` |
| **`SegmentationResult`** | Alpha matte / vector contour | `id`, `evidence_id`, `detection_id`, `mask_uri`, `foreground_ratio`, `confidence` |
| **`TrackingResult`** | Temporal trajectory across video | `id`, `video_evidence_id`, `target_detection_id`, `tracked_frames_count`, `average_confidence`, `occlusion_intervals` |
| **`EvidenceQualityReport`** | Technical audit of evidence file | `evidence_id`, `is_valid_format`, `resolution_width`, `resolution_height`, `sharpness_score`, `contrast_score`, `has_motion_blur`, `reconstruction_feasibility`, `issues` |
| **`CaptureRecommendation`** | Step-by-step camera instruction | `step_number`, `title`, `instruction`, `target_viewpoint`, `target_component`, `is_mandatory`, `example_good_uri`, `example_bad_uri` |
| **`CameraPose`** | Extrinsic & intrinsic camera matrix | `evidence_id`, `rotation_matrix` (3x3), `translation_vector` (3), `focal_length_pixels`, `principal_point`, `reprojection_error_pixels` |
| **`CoverageReport`** | Spherical viewpoint density audit | `registered_views_count`, `unregistered_views_count`, `estimated_coverage_percent`, `missing_viewpoint_angles`, `is_reconstruction_ready` |
| **`ReconstructionPlan`** | Execution plan and budget | `id`, `project_id`, `recommended_mode`, `selected_mode`, `target_quality`, `recommended_engine`, `pipeline_steps`, `estimated_duration_seconds`, `estimated_vram_mb` |
| **`ReconstructionRequest`** | Job dispatch specification | `id`, `project_id`, `evidence_collection_id`, `target_object_id`, `plan`, `output_formats`, `user_notes` |
| **`ProvenanceBreakdown`** | Surface geometry attribution | `percentage_evidence_observed`, `percentage_surface_interpolated`, `percentage_ai_estimated` |
| **`ReconstructionResult`** | Output mesh & metadata | `id`, `request_id`, `status`, `primary_asset_uri`, `raw_mesh_uri`, `blend_project_uri`, `vertex_count`, `face_count`, `is_watertight`, `bounding_box_extents`, `provenance` |
| **`AssetQualityReport`** | Multi-metric validation report | `id`, `result_id`, `silhouette_iou`, `silhouette_precision`, `silhouette_recall`, `chamfer_distance`, `f_score`, `is_watertight`, `main_component_ratio`, `quality_rating` |
| **`ExportedAsset`** | Client download package | `id`, `result_id`, `format`, `file_uri`, `file_size_bytes`, `includes_embedded_textures`, `download_url`, `created_at` |

---

## 3. Inventory of the 16 Modular Engine Interfaces

Implemented in `packages/contracts/interfaces.py` as Python `abc.ABC` abstract classes:
1. `ObjectDetector`: Detects 2D candidate objects in images.
2. `ObjectUnderstandingEngine`: Analyzes components, symmetry, material, and complexity.
3. `SegmentationEngine`: Generates foreground alpha masks.
4. `ObjectTracker`: Tracks objects temporally in video.
5. `EvidenceAnalyzer`: Audits sharpness, exposure, and photogrammetric overlap.
6. `CaptureGuidanceEngine`: Compiles personalized capture directives.
7. `ReconstructionPlanner`: Selects mode, engine, and resource budgets.
8. `CameraPoseEstimator`: Executes Structure-from-Motion (SfM).
9. `DenseReconstructionEngine`: Executes Multi-View Stereo (MVS).
10. `GenerativeReconstructionEngine`: Executes feed-forward neural 3D synthesis.
11. `HybridReconstructionEngine`: Fuses observed photogrammetry with generative infill.
12. `MeshProcessor`: Executes topology cleaning and quadric decimation.
13. `TextureProcessor`: Bakes camera photos into UV texture maps.
14. `MaterialEstimator`: Synthesizes PBR material texture maps.
15. `QualityValidator`: Computes silhouette IoU, precision, and recall.
16. `AssetExporter`: Converts meshes into GLB, OBJ, FBX, STL, and BLEND.

---

## 4. TypeScript Interoperability & Schema Export

All 18 contracts are exported as standalone JSON Schemas via:
```bash
python -m packages.contracts.schema_export
```
Output location: [artifacts/contracts_schemas/](file:///d:/My%20Projects/ObjectForgeAI/artifacts/contracts_schemas/)  
Manifest: [contracts_manifest.json](file:///d:/My%20Projects/ObjectForgeAI/artifacts/contracts_schemas/contracts_manifest.json)

In Phase 04, `json-schema-to-typescript` will ingest these schemas into `apps/web/src/types/contracts.ts`, ensuring 100% type synchrony between Python and TypeScript.
