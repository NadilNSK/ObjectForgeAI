# ObjectForge AI — Phase 02 Engineering Handover
## Transition to Full-Stack Web Application Infrastructure & Cloud Architecture

---

## 1. Project Milestone Overview

With the completion of **Phase 01G**, the foundational AI and 3D reconstruction algorithmic core of **ObjectForge AI** is verified, production-hardened, and benchmarked:
- **Phase 01A–01B:** Baseline environment, TripoSR adapter, and Blender 4.2 LTS validation.
- **Phase 01C.1–01C.3B:** Real object understanding, YOLO-World open-vocabulary detection, SAM2 / FastSAM segmentation, and adaptive foreground extraction.
- **Phase 01C.4:** Intelligent evidence quality analysis and capture guidance.
- **Phase 01C.5:** Multi-view camera pose estimation (COLMAP / PyCOLMAP SfM).
- **Phase 01C.6:** Dense 3D reconstruction, multi-view stereo, and Poisson surface meshing.
- **Phase 01C.7:** UV unwrapping, photographic texture projection, and PBR packaging.
- **Phase 01D:** Video-to-3D keyframe selection and orbital reconstruction.
- **Phase 01E:** Hybrid AI reconstruction combining photogrammetric evidence with generative priors.
- **Phase 01F:** Topology repair, watertight manifold generation, multi-LOD generation, and PBR estimation.
- **Phase 01G:** Rigorous geometric accuracy benchmarking against ground-truth CAD geometry.

**Automated Test Baseline:** **183 passing tests (100% pass rate in 352.65s)**.
**Contract Schemas:** **63 versioned JSON schemas**.

---

## 2. Phase 02 Objectives & Scope

Phase 02 transitions ObjectForge AI from a Python CLI engine into a professional, distributed, full-stack web application:

```mermaid
flowchart TD
    Client["React + Three.js Web Client\n(Desktop & Mobile Web)"] -->|REST / Multipart Upload| API["FastAPI Gateway & Orchestrator\n(Auth, Ingestion, Task Scheduling)"]
    API -->|Async Job Queue| Redis[("Redis Message Broker & Cache")]
    API -->|Metadata & Provenance| DB[("PostgreSQL Database")]
    Redis --> Worker1["Reconstruction Worker 1\n(Photogrammetry / Video / SfM)"]
    Redis --> Worker2["Reconstruction Worker 2\n(Neural Prior / TripoSR)"]
    Redis --> Worker3["Optimization Worker 3\n(Topology Repair / LODs / PBR)"]
    Worker1 --> Storage[("Object Storage\nArtifacts & Glb Models")]
    Worker2 --> Storage
    Worker3 --> Storage
    API -->|WebSocket / SSE Stream| Client
    Storage -->|CDN / Presigned URL| Client
```

---

## 3. Phase 02 Module Breakdown

### 2.1 Backend Architecture (FastAPI & Async Worker Fabric)
1. **API Gateway (`apps/api/`):**
   - RESTful endpoints for evidence upload (photos, videos, archives).
   - Async task submission with configurable reconstruction profiles (Fast Low-VRAM, Balanced, High Quality, Ultra).
   - Real-time job progress streaming via WebSockets and Server-Sent Events (SSE).
   - Provenance attribution and quality report endpoints.
2. **Distributed Task Queue (`workers/`):**
   - Celery / ARQ worker architecture with Redis broker.
   - Resource isolation for heavy CUDA / CPU reconstruction jobs.
   - Graceful job cancellation, timeout enforcement, and memory reclamation.
3. **Database & Persistence:**
   - PostgreSQL / SQLAlchemy async ORM models capturing project workspaces, evidence items, reconstruction jobs, and asset metadata.
   - S3-compatible object storage abstraction (MinIO / AWS S3 / GCS) for raw evidence, intermediate point clouds, and exported assets.

### 2.2 Frontend Architecture (React + Vite + Three.js)
1. **Interactive Web Client (`apps/web/`):**
   - React 18 / TypeScript / Vite / Tailwind CSS / shadcn/ui.
   - Three.js / React Three Fiber interactive 3D viewport with environment lighting, PBR shader support, wireframe toggles, and multi-LOD switching.
   - Side-by-side comparison slider for ground-truth vs reconstructed assets.
   - Interactive capture guidance visualizer showing camera poses and evidence coverage spheres.
2. **Capture Guidance Assistant:**
   - Client-side pre-flight checks (blur detection, resolution validation, aspect ratio warnings) prior to large upload.

---

## 4. Key Architectural Contracts & Reusable Assets

All Phase 02 services must reuse the existing Phase 01 domain contracts in `packages/contracts/models.py`:
- `ReconstructionRequest` & `ReconstructionPlan`
- `EvidenceCollection` & `EvidenceItem`
- `AccuracyMetricSet` & `AccuracyBenchmarkReport`
- `AssetOptimizationResult` & `AssetLOD`
- `HybridReconstructionResult` & `ProvenanceMap`

---

## 5. Entry Point & Next Action

Begin **Phase 02A — Backend Application Architecture and Task Queue Setup**:
1. Create `apps/api/` and configure FastAPI application with CORS and authentication stubs.
2. Configure Celery / Redis task queue runner wrapping existing `scripts/reconstruct_*.py` and `engines/` pipelines.
3. Establish database schemas for users, projects, evidence collections, and reconstruction runs.
