# Phase 03 Implementation Plan: Backend APIs and Reconstruction Worker Integration

**Project:** ObjectForge AI  
**Phase:** Phase 03 — Backend APIs and Reconstruction Worker Integration  
**Starting Baseline:** 197 passing automated tests  
**Protocol:** AGENTS.md 6-step cycle (`Inspect -> Plan -> Implement -> Execute -> Verify -> Report`)

---

## 1. Architectural Scope

Phase 03 connects the full-stack infrastructure built in Phase 02 to the computer vision, photogrammetry, video-to-3D, hybrid AI, and asset optimization engines developed in Phase 01 through Phase 01G.

```
   FastAPI Gateway (/api/v1/)
       ├── /auth                     (Argon2id + PyJWT)
       ├── /projects                 (CRUD + per-user isolation)
       ├── /projects/{id}/evidence   (Upload, analyze, recognize, segment)
       ├── /projects/{id}/jobs       (Submit, cancel, status, SSE stream)
       ├── /projects/{id}/assets     (List, inspect, authorized download, provenance)
       └── /reconstruction           (Profiles, capability discovery, estimates)
                   │
                   ▼ (Celery task dispatch via Redis)
   Celery Worker (apps/worker/)
       ├── apps.worker.tasks.reconstruction.run_reconstruction_pipeline
       │       ├── Mode Router:
       │       │     • single_image_ai        -> TripoSREngineAdapter + Blender
       │       │     • photogrammetry         -> SfM + Dense MVS + UV Texturing
       │       │     • video_to_3d            -> VideoReconstructor + Keyframing
       │       │     • hybrid_ai              -> HybridReconstructor (Gated consent)
       │       │     • optimized_asset        -> AssetOptimizer + PBR + LODs
       │       ├── Incremental Stage Progress (DB updates & SSE events)
       │       ├── Cancellation & Timeout Safeguards
       │       └── Honest Hardware Device Profiler (Rule 6 compliant)
                   │
                   ▼ (Artifacts & Provenance)
   Backing Storage & Database
       ├── PostgreSQL 16 (assets, provenance_records, jobs, evidence_files)
       └── MinIO S3 (objectforge-evidence, objectforge-artifacts)
```

---

## 2. Work Breakdown & Task Sequence

### Step 1: Pydantic v2 Schemas & Data Contracts (`apps/api/schemas/`)
- `apps/api/schemas/evidence_analysis.py`: Evidence quality, readiness score, capture guidance schemas.
- `apps/api/schemas/vision.py`: Detected objects, bounding boxes, visible components.
- `apps/api/schemas/segmentation.py`: Segmentation request, mask metadata, suitability report.
- `apps/api/schemas/asset.py`: 3D Asset metadata, formats, vertices, faces, LOD levels, provenance details.
- `apps/api/schemas/reconstruction_config.py`: Hardware capability discovery, profile choices, estimation request/response.
- Enhance `apps/api/schemas/job.py`: Job submit request with `consent_approximate_completion` flag, cancellation response, SSE event schema.

### Step 2: New & Extended API Route Handlers (`apps/api/routes/`)
- `apps/api/routes/evidence_analysis.py`: `/projects/{project_id}/evidence/analyze` and individual evidence file analysis.
- `apps/api/routes/vision.py`: `/projects/{project_id}/evidence/{evidence_id}/recognize` and target resolution.
- `apps/api/routes/segmentation.py`: `/projects/{project_id}/evidence/{evidence_id}/segment`.
- `apps/api/routes/reconstruction_config.py`: `/reconstruction/profiles` and `/projects/{project_id}/jobs/estimate`.
- `apps/api/routes/jobs.py`: Add cancellation (`POST /{job_id}/cancel`), streaming progress (`GET /{job_id}/stream`), and hybrid consent validation.
- `apps/api/routes/assets.py`: List project assets, get asset details, download asset binary (presigned or streamed), get provenance record.

### Step 3: Real Engine Integration in Celery Worker (`apps/worker/tasks/reconstruction.py`)
- Wire genuine reconstruction engines into worker:
  - Single-image mode: `TripoSREngineAdapter`.
  - Multi-view photogrammetry mode: `SparseReconstructor` + `DenseReconstructor` + `TexturedReconstructor`.
  - Video mode: `VideoReconstructor`.
  - Hybrid mode: `HybridReconstructor` (strict gating on `consent_approximate_completion`).
  - Optimized mode: `AssetOptimizer`.
- Support execution profiles: `FAST_LOW_VRAM`, `BALANCED`, `HIGH_QUALITY`, `CPU_FALLBACK`.
- Graceful cancellation checks between pipeline stages.
- Persist output files into MinIO S3 `objectforge-artifacts` and record in `assets` and `provenance_records` tables.

### Step 4: Security & Validation Hardening
- Upload file type & size validation in evidence endpoints.
- Hybrid consent verification: 400 Bad Request if missing.
- Strict project isolation across all new endpoints (403 Forbidden).

### Step 5: Automated Testing
- Unit tests:
  - `tests/unit/test_api_analysis_and_vision.py`
  - `tests/unit/test_api_reconstruction_config.py`
  - `tests/unit/test_api_assets_and_provenance.py`
  - `tests/unit/test_job_cancellation_and_consent.py`
- Integration tests:
  - `tests/integration/test_end_to_end_reconstruction_worker.py` (Full E2E: upload -> job dispatch -> engine execution -> MinIO asset storage -> authorized download).

### Step 6: Verification & Final Report
- Run all unit and integration tests (210+ total tests).
- Update `PROGRESS_TRACKER.md`, `README.md`, `AGENTS.md`.
- Deliver standard 8-section engineering report.
