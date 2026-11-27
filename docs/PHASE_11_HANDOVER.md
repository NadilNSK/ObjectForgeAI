# Phase 11 — Engineering Handover Specification

**Target Phase:** Phase 11 — GPU Acceleration and Distributed Processing (Multi-GPU Worker Scaling, Celery Concurrency Tuning, TensorRT / ONNX Runtime Acceleration, Dynamic CUDA Memory Allocation, CPU/GPU Hybrid Balancing, and Workload Telemetry)  
**Preceding Phase:** Phase 10 — Asset Exports, Formats, and External Tool Integrations (Certified with 290 passing tests and 0 build errors)  
**Date:** 2026-11-27  

---

## 1. Context and Baseline State

Phase 10 delivered a production-grade 3D asset export pipeline supporting:
- Multi-format conversion (`.glb`, `.gltf`, `.obj`, `.fbx`, `.blend`, `.stl`, `.ply`, `.usdz`).
- Destination-specific presets (Blender, Unreal Engine, Unity, 3D Printing, Web/LOD, Apple ARKit).
- PBR ORM channel packing (Red=AO, Green=Roughness, Blue=Metallic).
- Automated Level-of-Detail (LOD0, LOD1, LOD2) bundling in a single zip archive with manifest.
- Evidentiary provenance report (`provenance.json`) and geometric validation report (`validation_report.json`).
- Standalone embeddable WebGL model viewer route (`/embed/[id]`).
- Removal of static demonstration accuracy metrics in favor of live telemetry.

### Certified Baseline Metrics:
- **Backend Tests:** 242 passing automated tests (100% pass rate).
- **Playwright E2E Tests:** 48 passing tests across Desktop Edge and Mobile Edge.
- **Total Passing Tests:** 290 tests (100% pass rate, zero regressions).
- **Frontend Build Status:** Next.js 15 production build passing cleanly in 2.5s with zero errors or warnings.
- **Blender 4.2.0 Headless:** 100% verified for native `.blend`, `.fbx`, and `.usdz` exports.

---

## 2. Objective for Phase 11

Scale ObjectForge AI's reconstruction pipelines from single-machine consumer constraints to distributed, hardware-accelerated processing clusters. Optimize CUDA tensor allocation, worker concurrency scheduling, ONNX/TensorRT inference runtimes, and real-time distributed telemetry while strictly adhering to hardware honesty and low-VRAM safeguards (AGENTS.md Rule 5 & 6).

---

## 3. Tasks & Deliverables for Phase 11

1. **Distributed Celery Worker Scaling & Routing:**
   - Establish dedicated queue routing: `cpu_queue` (photogrammetry SfM, mesh optimization, export conversions) vs `gpu_queue` (neural reconstruction, segmentation inference, PBR estimation).
   - Implement dynamic worker auto-registration with hardware telemetry (CUDA capability, available VRAM, CPU core count).

2. **TensorRT & ONNX Runtime Model Acceleration:**
   - Benchmark and implement ONNX Runtime with TensorRT execution providers for TripoSR and SAM 2 vision models.
   - Establish automatic FP16 mixed-precision inference profiles to reduce VRAM consumption while preserving geometric reconstruction accuracy.

3. **Dynamic CUDA Memory Pool & Chunking Management:**
   - Enhance consumer 4 GB VRAM fallback chunking with dynamic gradient checkpointing and PyTorch CUDA caching allocator tuning (`max_split_size_mb`).
   - Implement out-of-memory (OOM) recovery with automatic graceful retry on CPU fallback without dropping the Celery job.

4. **Distributed Workload Telemetry & Prometheus Metrics:**
   - Expose Prometheus `/metrics` endpoint with queue depths, job execution latencies, GPU temperatures, VRAM utilization, and per-engine throughput.
   - Update job estimation APIs with real historical distributed latency distributions.

5. **Automated Testing & Regression Verification:**
   - Expand backend unit and integration tests covering multi-queue routing, ONNX fallback, and memory manager.
   - Ensure 100% pass rate across existing 290 tests.
   - Capture verified Phase 11 metrics and screenshots.
   - Deliver standard 8-section acceptance report.

---

## 4. Architectural Boundaries and Constraints

- **AGENTS.md Rule 6 (Hardware Safety & Honest Reporting):** Never report CPU execution as GPU. Verify actual tensor allocation on CUDA devices before reporting GPU acceleration. Gracefully handle low-VRAM constraints ($\le 4\text{ GB}$).
- **AGENTS.md Rule 1 (End-to-End Delivery):** Ensure workers remain runnable locally in Docker Compose or standalone dev mode without requiring cloud Kubernetes clusters.
- **AGENTS.md Rule 7 (Regression Prevention):** Preserve all 290 passing tests and production Next.js builds.
