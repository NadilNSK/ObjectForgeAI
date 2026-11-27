# Phase 06 — Engineering Handover Specification

**Document ID:** `docs/PHASE_06_HANDOVER.md`  
**Phase:** 06 — Live Camera Capture  
**Prerequisites:** Phase 05 completed (210 passing backend tests, 5 passing frontend tests, 10 passing Playwright E2E tests, verified Next.js production build)  
**Author:** Computer Vision & Full-Stack Engineering Team  
**Status:** READY FOR IMPLEMENTATION

---

## 1. Context and Objective

Phase 05 established the intelligent capture assistant, orbital trajectory guides, viewing dome coverage analytics, and target object review.

**Phase 06 Objective:**  
Implement live camera capture capabilities directly in the web browser. Enable real-time frame acquisition, client-side motion blur rejection, automated shutter triggering, and interactive AR-assisted orbital camera guidance.

---

## 2. Core Capabilities to Implement in Phase 06

1. **WebRTC / MediaDevices Camera Streaming:**
   - Multi-device camera selection (rear world-facing camera on mobile / USB webcams on desktop).
   - High-resolution video stream capture (1080p / 4K where supported).
   - Exposure lock and manual focus controls via Web Media Track constraints.

2. **Real-Time Client-Side Quality Gating (Web Worker / WASM):**
   - Lightweight frame-rate Laplacian sharpness filter running client-side.
   - Reject blurred frames before network upload to preserve bandwidth and storage.
   - Auto-shutter: automatically captures optimal frame when the user moves to an unrecorded viewing angle.

3. **Interactive Live AR Camera Arc Overlay:**
   - Overlay a 3D spherical wireframe dome on top of the live camera view.
   - Device orientation sensors (gyroscope / accelerometer via DeviceOrientation API) to track camera angle relative to target.
   - Visual dots indicating captured versus missing azimuth and elevation angles.

4. **Batch Ingestion Pipeline:**
   - Seamless streaming upload of auto-triggered frames to MinIO.
   - Live progress indicator showing frames captured (e.g. "24/36 photos captured").

---

## 3. Verification & Acceptance Criteria

1. Reliable camera stream initialization across modern desktop and mobile browsers.
2. Verified rejection of intentional motion blur frames during live stream.
3. Successful automated ingestion into existing project evidence collection.
4. All existing 210 backend tests, 5 frontend tests, and 10 Playwright tests must continue to pass with zero regressions.
5. Certified Next.js production build with exit code 0.
