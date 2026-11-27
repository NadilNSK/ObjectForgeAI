# Phase 07 — Evidence Management Workspace Handover Specification

## 1. Context & Baseline Implementation
- **Current Completed Implementation:** Phase 06 (*Intelligent Live Camera Capture: WebRTC, Client-Side Laplacian Edge Analytics, Live AR Viewfinder, Circular Orbital Compass, Auto-Shutter, MediaRecorder Turntable Video, Batch Ingestion*).
- **Backend Test Suite:** 214+ passing backend tests with zero regressions.
- **Frontend Test Suite:** 5 passing unit tests (`apps/web/tests/frontend_suite.test.mjs`) and 16 passing Playwright E2E tests (`capture_guidance.spec.ts` + `live_camera.spec.ts`).
- **Production Build:** Clean Next.js 15 build with 8 static routes generated, zero errors, zero warnings.

---

## 2. Objective for Phase 07
Create a dedicated, professional **Evidence Management Workspace** within the ObjectForge AI web application where users can inspect, curate, filter, and organize uploaded photographs, turntable videos, and live camera keyframes before dispatching them to reconstruction pipelines.

---

## 3. Scope of Tasks

1. **Enhanced Multi-File Drag-and-Drop Ingestion:**
   - Multi-file dropzone supporting concurrent uploads with progress bars.
   - Batch upload using `/api/v1/projects/{project_id}/evidence/batch`.
   - Client-side pre-validation: format validation, size checks, zero-byte rejection.

2. **Evidence Inspection Drawer & Deep Zoom/Pan:**
   - Side drawer / modal for full-resolution image inspection.
   - Deep zoom, pan, and pixel-level inspection tools.
   - EXIF metadata parser extracting camera make, model, focal length, 35mm equivalent, aperture, ISO, and exposure time.
   - Display computed image quality metrics (Laplacian variance sharpness, exposure histogram, detected foreground mask).

3. **Curated Thumbnail Grid & Filtering:**
   - Responsive thumbnail gallery with responsive pagination / virtualized scroll.
   - Sorting and filtering by sharpness score, exposure quality, file format (photo vs video), and capture timestamp.
   - Quick bulk actions: select all, delete selected, tag as primary calibration target.

4. **Retake & Recapture Workflows:**
   - Visual flagging of blurry, poorly exposed, or redundant evidence items.
   - Direct "Retake Viewpoint" action triggering the Live Camera modal or upload prompt targeted at the specific angle.

5. **Reconstruction Pipeline Readiness Integration:**
   - Live readiness meter updating dynamically as evidence is added, removed, or filtered.
   - Seamless one-click dispatch to Single Photo, Multi-View Photogrammetry, Video-to-3D, or Hybrid engines.

---

## 4. Key Constraints & Guidelines
- **Preserve Provenance:** Maintain cryptographic SHA-256 checksums and exact storage paths for all evidence files.
- **CPU & Low-VRAM Safety:** Maintain CPU fallback compatibility across all backend services.
- **Design Tokens:** Strict adherence to ObjectForge AI Dark Theme (`#09090B`, `#18181B`, `#27272A`, `#7C3AED`, `#06B6D4`).
- **Zero Regression:** Preserve all passing backend, frontend unit, and Playwright E2E test suites.
