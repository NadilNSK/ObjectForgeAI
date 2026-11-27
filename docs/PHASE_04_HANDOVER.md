# Phase 04 Handover: Frontend and UI Design System

**Date:** November 2026  
**From:** Phase 03 (Backend APIs and Reconstruction Worker Integration)  
**To:** Phase 04 (Frontend and UI Design System)  
**Status:** Ready for Immediate Implementation  
**Starting Test Baseline:** **207 passing automated tests**

---

## 1. Context & Starting State

Phase 03 completed the backend API and reconstruction worker integration:
- Complete versioned REST endpoints (`/api/v1/`) for evidence analysis, object recognition, foreground segmentation, hardware profiles/estimates, jobs, cancellation, SSE progress streaming, assets, and authorized downloads.
- Reconstruction engines integrated in Celery worker (`apps/worker/tasks/reconstruction.py`), outputting real `.glb` and `.obj` assets to MinIO S3.
- Provenance records and hybrid consent enforced.
- Next.js 15 / React 19 / TypeScript frontend scaffolded with successful production builds (`npm run build`).

---

## 2. Phase 04 Mission & Objectives

Transform the frontend into a responsive, production-grade 3D reconstruction and asset generation web application following the design tokens in `docs/UI_DESIGN_SYSTEM.md`:

1. **Interactive Three.js 3D Viewport (`apps/web/src/components/viewport/`):**
   - Replace placeholder with Three.js canvas loader supporting OrbitControls.
   - GLB / OBJ model loading via `GLTFLoader` and `OBJLoader`.
   - Render modes: Solid Lit, Wireframe overlay, Normal map visualization, and Surface Provenance Heatmap (coloring observed vs AI-estimated faces).
   - Camera preset buttons (Top, Front, Right, Isometric) and measurement grid.

2. **Multimodal Evidence Upload & Dropzone (`apps/web/src/components/evidence/`):**
   - Drag-and-drop multi-file upload for photographs and turntable videos.
   - Client-side image previews, thumbnail grid, and upload progress bars.
   - Evidence quality badges (sharpness, exposure, multi-view readiness score).

3. **Reconstruction Job Configuration & Real-Time Dashboard:**
   - Mode selector (`single_image`, `photogrammetry`, `video`, `hybrid`, `optimized_asset`).
   - Profile selector (`FAST_LOW_VRAM`, `BALANCED`, `HIGH_QUALITY`, `CPU_FALLBACK`).
   - Interactive Hybrid Consent Checkbox (with informative prompt explaining approximate completion).
   - Live stage progress tracker powered by `/api/v1/projects/{id}/jobs/{id}/stream` (SSE).

4. **Asset Inspection, Provenance & Export Cards:**
   - 3D model summary card (polygon count, vertex count, file size).
   - Provenance bar showing `% Evidence Observed` vs `% AI Estimated`.
   - One-click downloads for `.glb`, `.obj`, `.blend`.

---

## 3. Reference Contracts & Verified Endpoints

- Health: `GET /api/health`
- Auth: `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `GET /api/v1/auth/me`
- Projects: `GET /api/v1/projects`, `POST /api/v1/projects`, `GET /api/v1/projects/{id}`
- Evidence: `POST /api/v1/projects/{id}/evidence`, `GET /api/v1/projects/{id}/evidence`
- Quality: `POST /api/v1/projects/{id}/evidence/analyze`
- Vision: `POST /api/v1/projects/{id}/evidence/{evidence_id}/recognize`
- Segmentation: `POST /api/v1/projects/{id}/evidence/{evidence_id}/segment`
- Profiles: `GET /api/v1/reconstruction/profiles`
- Estimates: `POST /api/v1/projects/{id}/jobs/estimate`
- Jobs: `POST /api/v1/projects/{id}/jobs`, `GET /api/v1/projects/{id}/jobs/{id}`, `POST /api/v1/projects/{id}/jobs/{id}/cancel`
- Live Stream: `GET /api/v1/projects/{id}/jobs/{id}/stream`
- Assets: `GET /api/v1/projects/{id}/assets`, `GET /api/v1/projects/{id}/assets/{id}/download`, `GET /api/v1/projects/{id}/assets/{id}/provenance`

---

## 4. Verification Requirements

- All 207 automated backend and worker tests must remain 100% passing.
- Next.js production build (`npm run build`) must compile cleanly with zero errors.
