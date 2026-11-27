# Phase 03 Handover: Backend APIs and Reconstruction Worker Integration

**Date:** November 2026  
**From:** Phase 02 (Full-Stack Web Application Infrastructure)  
**To:** Phase 03 (Backend APIs and Reconstruction Worker Integration)  
**Status:** Ready for Immediate Implementation  
**Starting Test Baseline:** **197 passing automated tests**

---

## 1. Context & Starting State

Phase 02 established the full-stack infrastructure foundation:
- **FastAPI Gateway (`apps/api/`):** Running with CORS, JWT auth (`Argon2id`), project ownership isolation, health checks, evidence upload, and job dispatch endpoints.
- **Celery Worker & Task Queue (`apps/worker/`):** Configured with Redis broker and result backend, system telemetry profiler, and stage orchestration dispatcher (`run_reconstruction_pipeline`).
- **PostgreSQL 16 (`apps/api/db/`):** Versioned via Alembic with models for `User`, `Project`, `EvidenceFile`, `ReconstructionJob`, `Asset`, and `ProvenanceRecord`.
- **MinIO S3 Object Storage (`apps/api/services/storage_service.py`):** Configured with `objectforge-evidence` and `objectforge-artifacts` buckets and transparent local filesystem fallback.
- **Next.js Frontend Foundation (`apps/web/`):** Dashboard, auth pages, live system status widget, and interactive 3D viewport canvas container.

---

## 2. Phase 03 Mission & Objectives

Connect ObjectForge AI's existing reconstruction engines (established in Phase 01 through Phase 01G) to the asynchronous Celery workers and FastAPI endpoints:

1. **Reconstruction Engine Worker Integration:**
   - Wire existing photogrammetry engines (`engines/photogrammetry/`), video keyframing (`engines/video/`), and hybrid AI (`engines/triposr/`, `engines/hybrid/`) into `apps/worker/tasks/reconstruction.py`.
   - Implement mode routing:
     - `photogrammetry`: Structure-from-Motion (Colmap/PyColmap) + OpenMVS / dense meshing + UV texturing.
     - `video`: Video keyframe extraction + tracking + photogrammetry pipeline.
     - `single_image`: Neural generative inference (TripoSR).
     - `hybrid`: Registered photogrammetry + prior completion + provenance tracking.
     - `optimized_asset`: Topology repair + simplification + PBR material estimation.

2. **Real-Time Progress Streaming:**
   - Implement Server-Sent Events (SSE) or WebSocket endpoint (`/api/v1/projects/{project_id}/jobs/{job_id}/stream`) to stream live progress percentage, stage names, and log messages to the frontend.

3. **Asset Packaging & Provenance Storage:**
   - Save reconstructed outputs (`.glb`, `.obj`, `.blend`, `.ply`) into MinIO `objectforge-artifacts` bucket.
   - Record vertices, face counts, file sizes, and LOD levels in the `assets` table.
   - Record observed vs AI-estimated surface ratios in the `provenance_records` table.

4. **Task Cancellation and Failure Recovery:**
   - Implement job cancellation endpoint (`POST /api/v1/projects/{project_id}/jobs/{job_id}/cancel`).
   - Graceful cleanup of temporary working directories in Celery workers.

---

## 3. Key Files & Reference Contracts

- **Worker Dispatcher:** `apps/worker/tasks/reconstruction.py`
- **FastAPI Job Endpoints:** `apps/api/routes/jobs.py`
- **Storage Client:** `apps/api/services/storage_service.py`
- **Database Models:** `apps/api/db/models.py`
- **Reconstruction CLI Reference Implementations:**
  - `scripts/reconstruct_sparse.py` (SfM)
  - `scripts/reconstruct_dense.py` (Dense MVS)
  - `scripts/reconstruct_textured.py` (UV unwrapping & texture projection)
  - `scripts/reconstruct_video.py` (Video-to-3D)
  - `scripts/reconstruct_hybrid.py` (Hybrid AI + photogrammetry)
  - `scripts/optimize_asset.py` (Topology repair & PBR textures)

---

## 4. Verification & Testing Requirements

- All existing 197 tests must continue to pass 100%.
- New integration tests in `tests/integration/` must execute real (or mock) reconstruction pipeline jobs through the Celery worker, verifying database asset records and MinIO storage paths.
