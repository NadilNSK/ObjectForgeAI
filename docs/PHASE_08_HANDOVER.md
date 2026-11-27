# Phase 08 — Reconstruction Configuration and Job Management Dashboard Technical Handover

## 1. Overview & Handoff Context
- **Completed Baseline:** Phase 07 (*Intelligent Evidence Management Workspace*) has delivered an end-to-end evidence preparation suite including batch ingestion, deep zoom & pan inspection, EXIF & camera intrinsics extraction, 64-bit dHash duplicate detection, cross-evidence sequential overlap analysis, interactive target bounding box correction, and derivative mask editing.
- **Test Baseline:** **221 passing backend tests**, **5 passing frontend unit tests**, **24 passing Playwright E2E tests**, and **zero production build warnings**.
- **Next Approved Phase:** **Phase 08 — Reconstruction Configuration and Job Management Dashboard**.

---

## 2. Phase 08 Objectives

Connect the prepared evidence workspace and reconstruction configurations to a real-time, hardware-aware reconstruction monitoring dashboard. Users must be able to configure reconstruction parameters, select execution modes, monitor live multi-stage job execution progress via Server-Sent Events (SSE), gracefully cancel running jobs, and inspect worker health telemetry.

---

## 3. Detailed Phase 08 Engineering Tasks

1. **Reconstruction Profile Customization UI (`apps/web/src/components/studio/ReconstructionConfigPanel.tsx`):**
   - Provide interactive controls for engine modes: `single_image`, `photogrammetry`, `video`, and `hybrid`.
   - Quality profile selection: `fast` (50k faces, nominal features), `balanced` (150k faces, dense MVS), `high` (300k faces, multi-scale features), `ultra` (500k+ faces, multi-pass refinement).
   - Parameter overrides: feature matcher (`SIFT`, `ORB`), dense reconstruction algorithm (`Poisson`, `Delaunay`), topology repair flags, non-manifold edge removal, hole-filling radius, UV texture resolution (1024, 2048, 4096), and PBR material estimation (roughness, metallic, normal maps).

2. **Hardware-Aware Scheduling & Low-VRAM Protection:**
   - Display real-time hardware telemetry: CPU cores, available RAM, detected CUDA device, and available VRAM.
   - Enforce low-VRAM safeguards: When running on consumer hardware (e.g., $\le 4$ GB VRAM), display amber warning banners, adjust chunk sizes, and provide automatic CPU fallback profiles.
   - Maintain explicit user consent prompts for Hybrid AI generative completion (`consent_approximate_completion`).

3. **Real-Time Job Dashboard & Live Progress Streaming (`apps/web/src/app/jobs/page.tsx`, `JobProgressCard.tsx`):**
   - Connect to backend Server-Sent Events stream: `GET /api/v1/projects/{project_id}/jobs/{job_id}/stream`.
   - Render multi-stage pipeline stepper:
     1. `EVIDENCE_PREPARATION` (Intrinsics, masks, frame decimation)
     2. `FEATURE_EXTRACTION` (Keypoint matching, epipolar geometry)
     3. `SPARSE_RECONSTRUCTION` (SfM camera pose estimation, bundle adjustment)
     4. `DENSE_RECONSTRUCTION` (MVS depth maps, point cloud fusion)
     5. `MESH_SURFACE_GENERATION` (Poisson meshing, topology repair, LODs)
     6. `TEXTURE_AND_PBR_BAKING` (UV parameterization, seam harmonization, material maps)
     7. `ASSET_PACKAGING` (GLB/OBJ export, provenance summary, thumbnail generation)
   - Display live numeric progress (0-100%), current stage description, elapsed execution time, and estimated remaining time.

4. **Job Control & Lifecycle Actions:**
   - Implement graceful job cancellation (`POST /api/v1/projects/{project_id}/jobs/{job_id}/cancel`).
   - Implement job retry with identical configuration or modified parameters.
   - Idempotent submission: Prevent duplicate job creation when a job with identical evidence and parameters is already running.

5. **Historical Jobs Library & Telemetry Drawer:**
   - Tabular and card view of past jobs filtered by status: `ALL`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`.
   - Detailed job logs inspection drawer showing structured Celery worker logs, memory utilization, and failure traceback if aborted.
   - 1-click action to view completed 3D asset in Studio Viewport or export asset package.

6. **Automated Testing & Regression Certification:**
   - Backend unit tests (`tests/unit/test_phase08_job_dashboard.py`) verifying SSE stream emissions, cancellation signals, and low-VRAM fallback logic.
   - Playwright E2E tests (`apps/web/e2e/reconstruction_dashboard.spec.ts`) verifying job configuration, real-time progress bar animation, cancellation interaction, and history filtering.
   - Capture desktop and mobile screenshots into `artifacts/phase08/screenshots/`.

---

## 4. Architectural Contracts & Interfaces

- **Backend Route:** `apps/api/routes/jobs.py`
  - `POST /api/v1/projects/{project_id}/jobs` (Submission)
  - `GET /api/v1/projects/{project_id}/jobs` (Listing)
  - `GET /api/v1/projects/{project_id}/jobs/{job_id}` (Status & progress)
  - `POST /api/v1/projects/{project_id}/jobs/{job_id}/cancel` (Cancellation)
  - `GET /api/v1/projects/{project_id}/jobs/{job_id}/stream` (SSE EventStream)
  - `POST /api/v1/projects/{project_id}/jobs/estimate` (Resource & time estimator)
- **Database Models:** `apps/api/db/models.py` (`ReconstructionJob`, `AssetRecord`, `ProvenanceRecord`)
- **Celery Tasks:** `apps/api/workers/tasks.py` (`execute_reconstruction_pipeline`)

---

## 5. Persistent Engineering Guidelines
- **Physical Provenance:** Never report AI generative completions as ground truth photographic observations.
- **Hardware Safety:** Honest device reporting. CPU execution must never be disguised as GPU.
- **Regression Prevention:** Preserve all 221 passing backend tests, 5 frontend tests, and 24 Playwright E2E tests.
