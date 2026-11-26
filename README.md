# ObjectForge AI

> **Intelligent Multimodal 3D Object Reconstruction and Asset Generation Platform**  
> *Tagline: Capture Reality. Create in 3D.*

---

## 1. Overview
ObjectForge AI is an advanced, production-oriented computer vision and graphics platform designed to reconstruct real-world objects into editable, textured, production-grade 3D digital assets.

Unlike systems that merely output novel views, neural radiance fields (NeRFs), or unmeshed Gaussian splats, ObjectForge AI delivers **actual 3D geometry** consisting of indexed vertices, polygonal faces, surface normals, and standard material mappings (GLB, OBJ, FBX, STL, etc.) ready for immediate use in professional 3D DCC tools like Blender, Maya, Unreal Engine, and Unity.

## 2. Core Capabilities & Future Roadmap
- **Multimodal Visual Inputs:** Single images, multi-view image sets, turntable video sequences, multi-camera feeds, and live sensory capture.
- **Production Asset Outputs:** Standard 3D formats (`.glb`, `.gltf`, `.obj`, `.fbx`, `.stl`, `.ply`, `.blend`, `.usdz`).
- **Low-VRAM & Edge Optimization:** Native support for standard consumer GPUs (4 GB VRAM) using chunked inference, mixed-precision evaluation, and dynamic CPU offloading.
- **Modular Engine Adapters:** Extensible architecture decoupling input ingestion and geometry post-processing from the underlying AI reconstruction engine.

## 3. Project Structure
```
ObjectForgeAI/
├── apps/                 # User interfaces (Web, CLI, Desktop)
├── services/             # Backend microservices and API gateways
├── packages/             # Shared libraries (core geometry, image processing)
├── engines/              # AI reconstruction engine adapters (TripoSR, SF3D, etc.)
├── scripts/              # Automation, diagnostic, and reconstruction CLIs
├── tests/                # Unit and integration test suites
├── docs/                 # Architectural specifications, benchmarks, and guides
├── datasets/             # Sample inputs and test benchmarks
├── artifacts/            # Generated 3D assets, diagnostics, and visual logs
├── benchmarks/           # Performance, memory, and geometry benchmark metrics
├── infrastructure/       # Container definitions, deployment manifests
└── configs/              # Execution profiles and runtime settings
```

## 4. Phase 01 & 01B: Technical Feasibility & Reconstruction Remediation
- **Baseline AI Engine:** TripoSR v1.0.0 (`stabilityai/TripoSR`, commit `107cefd`) running official 1.67 GB pretrained weights.
- **Dynamic ViT State Mapping:** Backward-compatible state_dict key mapper translating legacy HuggingFace ViT layer names to modern Transformers architectures.
- **Controlled Geometry Budget:** Elimination of defective polygon counts (40 faces to 17.5M faces); all assets now reconstruct within a controlled 10,000–20,000 polygon budget.
- **Mesh Post-Optimization:** Automated degenerate face removal, noise cluster filtering, and quadric decimation with KDTree vertex color retention (`engines/mesh_optimizer.py`).
- **Blender Headless Pipeline:** Standalone portable Blender 4.2.0 (LTS) automated headless execution (`tools/blender/`), importing GLB, verifying mesh objects and vertex colors, generating native `.blend` files, verifying file reopening, and rendering viewport previews.
- **Independent Quality Evaluator:** `scripts/evaluate_quality.py` independently computes silhouette IoU, precision, recall, and topology health, achieving 100% `EXCELLENT` ratings.
- **Custom Flashlight Reconstruction:** Validated reconstruction of real-world user photograph (`datasets/custom/flashlight/images (4).jpg`), generating watertight 15,340-face mesh with native `.blend` and 6 canonical perspective renders.

## 5. Phase 01C.1: Full-Stack Web Architecture & Data Contracts
- **Versioned Data Contracts:** Implemented 18 Pydantic v2 domain schemas in `packages/contracts/models.py` with explicit confidence and provenance tracking.
- **Modular Engine Interfaces:** 16 abstract base classes declared in `packages/contracts/interfaces.py` defining clean contracts for detection, understanding, segmentation, guidance, SfM, MVS, meshing, and export.
- **Full-Stack Monorepo Design:** Complete architectural specification for Next.js 15 App Router, FastAPI async gateway, Redis task queues, and MinIO S3 storage (`docs/WEB_APPLICATION_ARCHITECTURE.md`).
- **UI Design System:** Dark-first engineering SaaS design tokens, typography, and interactive Three.js 3D viewport specifications (`docs/UI_DESIGN_SYSTEM.md`).
- **Automated Verification:** 40 comprehensive automated tests passing 100% in 6.04 s (`python -m pytest tests/ -v`).

## 6. Phase 01C.2: Intelligent Object Recognition & Semantic Understanding
- **Multi-Tier Vision Architecture:** Fast-path standard 80-class COCO detection (`YOLOv8n`, 6.5 MB), promptable zero-shot open-vocabulary detection (`YOLO-World v2`, 25.9 MB), and saliency contour proposals for novel/unfamiliar objects.
- **Target Disambiguation & Selection:** Interactive target resolver (`TargetSelector`) supporting detection ID selection, manual bounding boxes, and reversible suggestions without blindly assuming the largest object.
- **Visible Component Decomposition:** Zero-shot sub-component localization (`ComponentAnalyzer`) querying candidate prompts (lens, grip, seat, sole, gears) with real inference rather than hardcoding.
- **Photometric & Geometric Characteristics:** Image-level K-means color clustering (RGB & Hex), mean luminance, saturation, edge density, aspect ratio, and highlight clipping (`CharacteristicAnalyzer`).
- **Personalized Capture Guidance:** Dynamic photogrammetric capture checklists (`CaptureGuidanceGenerator`) with multi-elevation orbital rings and category-specific lighting/axial advice.
- **Automated Test Expansion:** 54 automated unit and integration tests passing 100% in 22.11 s (`python -m pytest tests/ -v`).

## 7. Quickstart & CLI Execution
Analyze an object photograph for detection, understanding, components, and capture guidance:
```bash
python scripts/analyze_object.py --input "datasets/test_suite_phase01c2/01_flashlight.jpg" --output "artifacts/phase01c2/01_flashlight" --device cpu --query "flashlight,lens,grip,strap"
```

Reconstruct any 2D image into an optimized 3D mesh with Blender validation and perspective renders:
```bash
python scripts/reconstruct.py --input datasets/custom/flashlight/"images (4).jpg" --output artifacts/phase01b/flashlight --profile FAST_LOW_VRAM --render-views --validate-blender
```

Run independent visual quality evaluation:
```bash
python scripts/evaluate_quality.py --mesh artifacts/phase01b/flashlight/model.glb --input datasets/custom/flashlight/"images (4).jpg" --preprocessed artifacts/phase01b/flashlight/processed_input.png --output-dir artifacts/phase01b/flashlight/quality --run-id flashlight
```

Execute full automated test suite:
```bash
python -m pytest tests/ -v
```
