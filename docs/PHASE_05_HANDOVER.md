# Phase 05 — Engineering Handover Specification

**Document ID:** `docs/PHASE_05_HANDOVER.md`  
**Phase:** 05 — Intelligent Capture and Evidence Guidance  
**Prerequisites:** Phase 04 completed (207 passing backend tests, 5 passing frontend tests, verified Next.js production build)  
**Author:** Full-Stack & 3D Computer Vision Engineering Team  
**Status:** READY FOR IMPLEMENTATION

---

## 1. Context and Objective

Phase 04 established the complete web application foundation, including the interactive Three.js 3D viewport, project management, and reconstruction dispatch.

**Phase 05 Objective:**  
Implement intelligent capture assistance and live evidence guidance to assist users in acquiring optimal photographic and video evidence. This prevents common photogrammetry failure modes (insufficient parallax, excessive motion blur, improper lighting, incomplete angular coverage) *before* long reconstruction jobs are launched.

---

## 2. Core Capabilities to Implement in Phase 05

1. **Angular Coverage & Viewpoint Sphere Tracking:**
   - Map uploaded or streamed multi-view images onto a discretized viewing sphere (hemisphere around the object).
   - Calculate azimuth and elevation coverage density.
   - Detect coverage gaps (e.g. missing top views, backside blind spots).

2. **Real-Time Evidence Quality & Blur Analysis:**
   - Fast Laplacian variance and FFT high-frequency energy metrics per image.
   - Exposure and dynamic range histograms (identifying underexposed/clipped highlights).
   - Rejection warnings for unusable photographs with actionable remediation tips.

3. **Camera Trajectory & Arc Guidance:**
   - Detect camera motion patterns (e.g., circular turntable vs orbital fly-around).
   - Visual trajectory arcs plotted in the 3D viewport illustrating camera positions relative to the object.

4. **Interactive Capture Feedback Widget:**
   - Visual coverage heatmap widget integrated into `apps/web/src/components/studio/LeftPanel.tsx` and a dedicated capture modal.
   - Live "Readiness Score" indicating whether current evidence is sufficient for high-fidelity SfM/MVS reconstruction.

5. **Camera Intrinsics & Calibration Guidance:**
   - EXIF metadata parser extracting focal length, sensor size, aperture, and ISO.
   - Identify mixed-focal length collections or unsuitable digital zooms.

---

## 3. Interfaces & Contracts

Phase 05 will extend the evidence contracts in `packages/contracts/`:
- `EvidenceQualityReport`: Add `coverage_hemisphere_percent`, `azimuth_gaps_deg`, and `recommended_next_viewpoint`.
- FastAPI route: `POST /api/v1/projects/{id}/evidence/coverage` returning viewing sphere tessellation and coverage percentages.
- Three.js integration: Viewing dome visualization component overlaying camera frustums around the target object in `ThreeViewport.tsx`.

---

## 4. Verification & Acceptance Criteria

1. Accurate computation of viewing angle coverage across diverse synthetic and real datasets.
2. Verified identification of coverage gaps on real multi-view test collections.
3. Interactive 3D camera frustum and coverage dome visualization in the web studio viewport.
4. All existing 207 backend tests and 5 frontend tests must continue to pass with 0 regressions.
5. Certified Next.js production build with exit code 0.
