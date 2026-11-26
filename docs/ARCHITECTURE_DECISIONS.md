# ObjectForge AI — Architecture Decision Records (ADRs)
## Formal Architecture Decision Records (ADR-001 through ADR-015)

**Document Version:** 2.0.0  
**Status:** Living Architectural Record  
**Last Updated:** 2026-11-26  

---

## Index of Architectural Decisions

- **ADR-001:** Selection of TripoSR as Baseline Generative 3D Engine
- **ADR-002:** Dual Python Runtime Strategy (Python 3.14 for Web/API, Python 3.12 for CUDA)
- **ADR-003:** Adapter-Based Engine Architecture & EngineRegistry Factory
- **ADR-004:** Backward-Compatible ViT State_Dict Tensor Mapping in Transformers 5.x
- **ADR-005:** Post-Reconstruction Mesh Optimization & Quadric Decimation Pipeline
- **ADR-006:** Headless Portable Blender 4.2 LTS Integration via Academic Mirror
- **ADR-007:** Independent 2D-3D Silhouette IoU Quality Evaluation Framework
- **ADR-008:** Ground-Truth Hardware Reporting & 4 GB VRAM Low-Memory Safeguards
- **ADR-009:** Full-Stack Monorepo Structure (`apps/`, `packages/`, `engines/`)
- **ADR-010:** Versioned Typed Data Contracts via Pydantic v2 & JSON Schema Export
- **ADR-011:** Three-Stage Cascading Object Recognition (YOLO / Grounding DINO / SAM 2)
- **ADR-012:** Dynamic Component-Based Capture Guidance Engine
- **ADR-013:** Triad of Reconstruction Modes (Quick AI, Accurate Scan, Hybrid Pro)
- **ADR-014:** Asynchronous Task Queue & Decoupled High-VRAM Cloud Workers
- **ADR-015:** Client-Side 3D Viewport Powered by Three.js / React Three Fiber
- **ADR-016:** Mesh Optimizer Risks, Disconnected Component Safeguards & Dimension Disclaimers
- **ADR-017:** Multi-Tier Vision Architecture, Open-Vocabulary Recognition & License Boundary

---

## Detailed Decision Records

### ADR-001: Selection of TripoSR as Baseline Generative 3D Engine
- **Status:** Approved & Implemented
- **Context:** ObjectForge AI requires a pretrained feed-forward 3D reconstruction model capable of running on consumer hardware (4 GB VRAM) under Windows 11.
- **Alternatives Considered:** Stable Fast 3D (high VRAM requirement), InstantMesh (diffusion UNet overhead), Hunyuan3D-2 (>16 GB VRAM), TRELLIS (>12 GB VRAM).
- **Decision:** Select TripoSR (`stabilityai/TripoSR`, MIT license, ~1.5 GB weights) as the initial single-image baseline.
- **Consequences:** Enables fast single-image reconstruction (~25s) with vertex colors on local workstations.

### ADR-002: Dual Python Runtime Strategy
- **Status:** Approved & Implemented
- **Context:** System default Python is 3.14 (lacking prebuilt CUDA wheels for PyTorch). Python 3.12 is the mature Long-Term Support target for PyTorch CUDA wheels on Windows.
- **Decision:** Use Python 3.14 for standard web/API/contract orchestration and `.venv_gpu` (Python 3.12.10) for native CUDA acceleration.
- **Consequences:** Avoids building C++ extensions from source while ensuring stability.

### ADR-003: Adapter-Based Engine Architecture
- **Status:** Approved & Implemented
- **Context:** The system must not be tightly coupled to any single neural network or photogrammetry codebase.
- **Decision:** Define abstract interfaces in `engines/base.py` and `packages/contracts/interfaces.py`, managed by an `EngineRegistry` factory.
- **Consequences:** Allows hot-swapping or fanning out to alternative engines (COLMAP, SF3D, OpenMVS) without rewriting upstream APIs.

### ADR-004: Backward-Compatible ViT State_Dict Tensor Mapping
- **Status:** Approved & Implemented
- **Context:** Upstream TripoSR weights serialized in early 2024 used Transformers 4.38 (`encoder.layer.*`). When loaded in modern Transformers (5.x / 4.49+), layer keys follow `layers.*`, causing 200 key mismatches.
- **Decision:** Implement dynamic key translation in `engines/triposr_adapter.py`.
- **Consequences:** Restores 100% exact weight loading for official `stabilityai/TripoSR` checkpoints on modern Python environments.

### ADR-005: Post-Reconstruction Mesh Optimization & Quadric Decimation
- **Status:** Approved & Implemented
- **Context:** Raw marching cubes meshes contain floating noise clusters and excessive polygon density for web rendering.
- **Decision:** Implement `MeshOptimizer` with degenerate face removal, noise filtering, and C++ quadric decimation via `fast_simplification`, preserving vertex colors via KDTree nearest-neighbor queries.
- **Consequences:** Bounds output meshes to standard budgets (10k–20k faces) while preserving `model_raw.glb` for traceability.

### ADR-006: Headless Portable Blender 4.2 LTS Integration
- **Status:** Approved & Implemented
- **Context:** Official Blender downloads are gated by Cloudflare anti-bot challenges that break automated package managers.
- **Decision:** Sourced portable standalone Blender 4.2.0 (LTS) from the Clarkson University academic mirror (`mirror.clarkson.edu`) into `tools/blender/`.
- **Consequences:** Provides automated headless GLB import, mesh validation, `.blend` export, and viewport rendering without UAC elevation.

### ADR-007: Independent 2D-3D Silhouette IoU Quality Evaluation Framework
- **Status:** Approved & Implemented
- **Context:** Successful mesh serialization does not prove semantic reconstruction fidelity.
- **Decision:** Author `scripts/evaluate_quality.py` to independently compute silhouette IoU, precision, recall, and topology health against segmented foreground masks.
- **Consequences:** Automates defect detection, separating structural topology validation from semantic fidelity.

### ADR-008: Ground-Truth Hardware Reporting & 4 GB VRAM Safeguards
- **Status:** Approved & Implemented
- **Context:** Ground-Truth Rule #1 strictly forbids fabricating GPU execution metrics.
- **Decision:** Accurately report physical GPU hardware presence while transparently documenting PyTorch CUDA network download constraints and CPU execution timings.
- **Consequences:** 100% engineering integrity; establishes low-VRAM memory bounds ($\le 8,192$ point chunks).

### ADR-009: Full-Stack Monorepo Strategy
- **Status:** Approved & Adopted (Phase 01C.1)
- **Context:** The platform requires an integrated web client, orchestration API, background workers, and shared contracts.
- **Decision:** Establish monorepo structure: `apps/web` (Next.js 15), `apps/api` (FastAPI), `apps/worker` (Celery/ARQ), `packages/contracts` (Pydantic v2), `packages/shared`, and `engines/`.
- **Consequences:** Co-locates shared schemas while preserving independent deployment boundaries.

### ADR-010: Versioned Typed Data Contracts via Pydantic v2
- **Status:** Approved & Implemented (Phase 01C.1)
- **Context:** Client, API, and workers must share strongly typed, versioned data structures with explicit confidence and provenance.
- **Decision:** Author 18 versioned contracts in `packages/contracts/models.py` with automated JSON Schema export to `artifacts/contracts_schemas/`.
- **Consequences:** Guaranteed type safety across Python and TypeScript with zero schema drift.

### ADR-011: Three-Stage Cascading Object Recognition
- **Status:** Approved (Phase 01C.1)
- **Context:** Need real-time 2D detection, open-vocabulary flexibility, and precise instance segmentation within 4 GB VRAM.
- **Decision:** Cascade Stage 1 (YOLOv11-seg fast path + Grounding DINO open-vocabulary fallback) $\rightarrow$ Stage 2 (SAM 2 Lite / BiRefNet alpha matting) $\rightarrow$ Stage 3 (Heuristic & DINOv2 attribute extraction).
- **Consequences:** Real-time speed on common objects with graceful scaling to unfamiliar custom items.

### ADR-012: Dynamic Component-Based Capture Guidance Engine
- **Status:** Approved (Phase 01C.1)
- **Context:** Non-expert users produce inadequate photogrammetric overlap.
- **Decision:** Generate personalized capture checklists derived dynamically from the target object's identified components and symmetry.
- **Consequences:** Eliminates photogrammetry failure modes before processing begins.

### ADR-013: Triad of Reconstruction Modes
- **Status:** Approved (Phase 01C.1)
- **Context:** Users possess varying volumes of visual evidence (single image vs multi-view photo sets).
- **Decision:** Support three explicit modes: `Quick AI Generation` (feed-forward neural prior), `Accurate Object Scan` (evidence-based SfM + dense MVS), and `Hybrid Professional` (observed geometry + AI infill). Never silently substitute a lower-fidelity mode.
- **Consequences:** Transparent expectations regarding observed vs. hallucinated geometry.

### ADR-014: Asynchronous Task Queue & Decoupled High-VRAM Cloud Workers
- **Status:** Approved (Phase 01C.1)
- **Context:** Multi-view photogrammetry and large neural models take minutes to hours and exceed 4 GB VRAM.
- **Decision:** Decouple FastAPI from execution via Redis and Celery/ARQ workers. Design modular interfaces so heavy tasks can dispatch to remote cloud instances.
- **Consequences:** Web application remains responsive under heavy processing loads.

### ADR-015: Client-Side 3D Viewport Powered by Three.js / React Three Fiber
- **Status:** Approved (Phase 01C.1)
- **Context:** Users need real-time 3D inspection, wireframe toggles, and mesh decimation in the browser without server rendering latency.
- **Decision:** Build client-side viewport using Three.js, React Three Fiber, and Drei with OrbitControls, environment lighting, and WebGL 2.0.
- **Consequences:** 60 FPS interactive model inspection directly on desktop and mobile browsers.

### ADR-016: Mesh Optimizer Risks, Disconnected Component Safeguards & Dimension Disclaimers
- **Status:** Approved (Phase 01C.2 Remediation Record)
- **Context:** Phase 01B introduced automated mesh cleaning (`engines/mesh_optimizer.py`) with quadric decimation to target polygon counts (e.g. 20,000 faces) and connected-component filtering (< 5% volume). While this successfully eliminated extreme anomalies (40-face underdense and 17.5M-face overdense models), several fundamental engineering risks were identified:
  1. *Fixed Target Decimation Risks:* Rigidly decimating every mesh down to 10,000–20,000 faces regardless of geometric entropy causes irreversible loss of sharp knurling, embossed text, and mechanical bevels on intricate objects, while needlessly over-tessellating flat, simple objects (e.g. tabletops, cubes).
  2. *Aggressive Disconnected Component Deletion:* Deleting components below 5% volume prunes floating march cubes noise, but also risks inadvertently discarding legitimate, mechanically separated physical object parts (e.g. isolated buttons, screws, loose wrist-strap rings, antennas, or multi-part assemblies).
  3. *Coordinate Normalization vs. True Physical Dimensions:* Meshes exported from neural single-image prior models are defined in a normalized unit coordinate space $[-0.5, 0.5]$ or $[-1.0, 1.0]$. Describing these normalized extents as measured physical dimensions (e.g. millimeters) is scientifically false unless calibrated against physical fiducial markers or real-world photogrammetric camera baseline measurements.
- **Decision:**
  1. Retain the current optimizer as a temporary baseline for Phase 01B/01C single-view generative models, but flag all fixed-budget decimation outputs with provenance warning `decimation_fidelity_warning`.
  2. For multi-part and detailed objects, introduce curvature-adaptive decimation (error-bounded QEM) in Phase 01F rather than fixed-face decimation.
  3. Prohibit volume-based component deletion on multi-part assets without semantic component confirmation.
  4. Mandate that all spatial dimensions derived from single-image models be labeled `uncalibrated_normalized_units` and explicitly distinguished from physical metric measurements.
- **Consequences:** Protects geometric fidelity on complex assemblies, prevents silent deletion of valid sub-components, and enforces strict truth-in-dimensioning across the platform.

### ADR-017: Multi-Tier Vision Architecture, Open-Vocabulary Recognition & License Boundary
- **Status:** Approved (Phase 01C.2)
- **Context:** Physical objects uploaded for reconstruction span common household items (chairs, bottles, laptops) to highly specialized, unfamiliar items (custom flashlights, precision mechanical brackets, tools, artisanal sculptures). Standard detectors (YOLO trained on COCO) are limited to 80 closed classes and misclassify unfamiliar objects (e.g. classifying a flashlight as a 'skateboard' or 'scissors'). Furthermore, libraries like Ultralytics operate under AGPL-3.0, which imposes strict copyleft requirements if statically linked or distributed in proprietary software binaries.
- **Decision:**
  1. Adopt a multi-tier vision architecture in `engines/vision/`:
     - **Tier 1 (Fast-Path Standard Detection):** Lightweight COCO detector (`YOLOv8n`, 6.2 MB) for common closed-set objects.
     - **Tier 2 (Open-Vocabulary Zero-Shot Detection):** Promptable vision-language detector (`YOLO-World`, 24.7 MB) supporting arbitrary user-supplied textual queries (`flashlight`, `lens`, `strap`, `bracket`, `shoe sole`).
     - **Tier 3 (Salient Foreground & Contrast Proposal):** OpenCV-based Otsu/Canny edge and connected-component bounding box proposal for unknown, novel, or textually unclassified objects.
     - **Tier 4 (Manual User Target Selection):** Direct CLI and API contract allowing the user to select or adjust the target bounding box and label directly.
  2. Maintain strict license separation:
     - Software license (e.g. AGPL-3.0 for Ultralytics) is strictly isolated behind clean abstract interfaces (`packages/contracts/interfaces.py`).
     - In future proprietary deployments, vision detection runs as an isolated microservice container communicating strictly over JSON/REST/gRPC network boundaries, or falls back to permissively licensed alternatives (Apache 2.0 / MIT models like Florence-2 or MobileNet-SSD) when self-contained commercial distribution is required.
     - Model weights licenses are tracked independently from software code licenses.
  3. Never reject an object because semantic classification failed; unknown objects are flagged as `ObjectCategory.UNKNOWN` and remain 100% eligible for 3D reconstruction.
- **Consequences:** The platform reliably detects common and rare objects alike, respects open-source licensing boundaries, and provides seamless graceful degradation.
