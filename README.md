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

## 7. Phase 01C.3 & 01C.3B: Segmentation & Evidence-Based Accuracy Remediation
- **State-of-the-Art Neural Segmentation:** Integrated Meta SAM 2.1 Hiera Tiny (`models/segmentation/sam2.1_t.pt`, 74.5 MB), lifting flashlight IoU to **0.8550** (0.8651 boundary F1; 1.000 precision; 0% background leakage).
- **Multi-Engine Adaptive Planning:** `AdaptiveSegmentationPlanner` automatically selects between FastSAM-s, SAM 2.1 Tiny, and GrabCut based on capture profiles (`QUICK`, `STANDARD`, `PROFESSIONAL`).
- **High-Resolution Cropping:** `HighResRefiner` executes sub-pixel context-padded bounding box cropping and full-canvas remapping.
- **Topological Safeguards:** `ComponentPreserver` protects narrow features (straps, laces, chair legs) via Euclidean distance transforms; `MaskProcessor` preserves internal holes (mug handles, bracket bores).
- **Diagnostic Failure & Suitability Engine:** `SegmentationEvaluator` diagnoses empty masks, fragmentation, and background spillover, generating `SegmentationSuitabilityReport` with prescriptive actions (`USE_ORIGINAL_IMAGE_AND_MASK`, `RETAIN_BACKGROUND_FOR_REGISTRATION`).
- **Benchmark Suite:** Comprehensive evaluation across 13 test cases and 4 engines (`dev`, `val`, `eval_heldout` splits) with side-by-side error map visualizations.
- **Automated Test Expansion:** 75 automated tests passing 100% (`python -m pytest`).

## 8. Phase 01C.4: Intelligent Evidence Quality Analyzer & Capture Guidance
- **Evidence Ingestion Validation:** Multimodal validation for raster images (JPEG, PNG, WebP, TIFF, BMP) and video streams (MP4, MOV, AVI, MKV) with strict read-only preservation of original evidence.
- **Photometric & Sharpness Auditing:** Laplacian variance sharpness, motion blur detection, shadow/highlight clipping, RMS contrast, and foreground occupancy rating (`engines/evidence/quality_analyzer.py`).
- **Exact & Near-Duplicate Detection:** SHA-256 byte hashing for identical file identification; 64-bit difference hash (dHash) with Hamming distance threshold $\le 4$ for perceptual near-duplicate discovery.
- **RANSAC Geometric Verification:** Real SIFT/ORB keypoint matching with Lowe's ratio test ($0.75$) verified via RANSAC Fundamental Matrix ($FM\_RANSAC$, reprojection error $\le 3.0\text{px}$, confidence $0.99$).
- **Preliminary Covisibility Graph:** Topology clustering (BFS connected components), covisibility density, isolated frame discovery, and circular layout graph visualization (`connectivity_graph.png`).
- **Intelligent Capture Guidance:** Operational instructions for `QUICK`, `STANDARD`, and `PROFESSIONAL` profiles; object-aware advice for specular metals, transparent glass, dark rubber, thin structures, internal cavities, and video capture.
- **Reconstruction Readiness Assessment:** Transparent routing between single-view neural prior, multi-view photogrammetry, and hybrid fusion without silent approximations.
- **Automated Test Expansion:** **87 automated tests passing 100% in 55.21 s** (`python -m pytest`).

## 9. Phase 01C.5: Multi-View Camera Pose Estimation & Sparse Point Cloud Generation
- **Dual-Engine SfM Architecture:** Production PyCOLMAP 4.2.1 (BSD-3-Clause) with Google Ceres Solver bundle adjustment, paired with a zero-dependency OpenCV SfM fallback engine (`engines/photogrammetry/`).
- **6DoF Pose & Intrinsics Calibration:** Recovers calibrated camera rotation matrices $\mathbf{R}$, translation vectors $\mathbf{t}$, focal lengths, and principal points strictly adhering to `CameraPose` domain contracts.
- **Epipolar Verification & Parallax Safeguards:** Two-view initial pair selection verifying homography vs fundamental matrix inlier ratio ($H/F < 0.88$) and positive depth (cheirality condition) to prevent zero-parallax rotational failures.
- **Sparse 3D Point Cloud Export:** Triangulates multi-view 3D points and exports standard ASCII `.ply` point clouds with vertex coordinates, RGB vertex coloration, and reprojection error statistics.
- **Foreground Mask Filtering:** Suppresses background clutter and turntable pedestal noise using binary foreground silhouette masks during SIFT feature detection.
- **Unsuitable Evidence Rejection:** Gracefully handles single-image and disjoint non-overlapping image sets with status `FAILED` and transparent diagnostic reporting.

## 10. Phase 01C.6: Dense Multi-View Stereo (MVS) & Surface Mesh Generation
- **Dense Stereo Fusion & Metric Rectification:** Resilient CPU-bounded multi-view stereo engine (`engines/dense/stereo_fusion.py`) executing pairwise metric epipolar rectification (`cv2.stereoRectify`), Semi-Global Block Matching (StereoSGBM), and metric 3D reprojection via perspective matrix $Q$.
- **Spatial Voxel Grid Downsampling & Outlier Filtering:** Quantizes point clouds to 3D uniform spatial voxel grids for memory-bounded operation and executes statistical outlier removal (SOR) based on local $k$-NN distance distributions.
- **Local PCA Surface Normal Estimation:** Computes local covariance matrices across spatial neighborhoods, disambiguating outward normal orientation via line-of-sight checks to recording camera centers.
- **Surface Mesh Reconstruction & Manifold Cleanup:** Screened Poisson surface reconstruction via `pycolmap.poisson_meshing` with automatic fallback to 3D Delaunay / convex hull meshing, manifold repair, and quadric decimation simplification (`engines/dense/meshing.py`).
- **Multi-Format Asset Export & Headless Blender Validation:** Exports `.ply`, `.obj`, and `.glb` assets; validates polygon geometry and renders perspective previews with headless Blender 4.2 LTS.
- **Automated Test Expansion:** **118 automated tests passing 100%** (`python -m pytest`).

## 11. Phase 01C.7: UV Mapping, Multi-View Texture Reconstruction & Material Generation
- **Automated UV Parameterization:** Headless Blender 4.2 LTS Smart UV project (`bpy.ops.uv.smart_project(angle_limit=66, island_margin=0.02)`) producing non-overlapping charts with pure-Python conformal box fallback.
- **Calibrated Multi-View Optical Projection:** Angle of incidence cosine weighting ($\cos(\theta) > 0.2588$), cheirality filtering ($z_{cam} > 0.05$), sensor boundary margin checks ($2\%$), distance falloff ($1/d^2$), and optional foreground mask testing.
- **Exposure Balancing & Gutter Padding:** Cross-camera luminance gain balance ($[0.8, 1.25]$), sub-patch affine triangle warping via OpenCV, and 5-pixel morphological gutter inpainting via Telea to eliminate dark mipmap seams.
- **PBR Material Map Baking:** Bakes diffuse Albedo atlas (`albedo.png`), tangent-space Normal map via Sobel gradients (`normal.png`), and surface Roughness map modulated by specular highlights (`roughness.png`).
- **Production Asset Export & Blender Ingestion:** Exports textured `.glb` (glTF 2.0 with embedded texture), `.obj`/`.mtl`, and native Blender `.blend` scenes with Principled BSDF shader networks; verifies scene rendering (`preview_render.png`).
- **Surface Provenance Tracking:** Explicitly tracks directly observed photographic evidence vs interpolated vs AI-estimated regions.
- **Automated Test Expansion:** **133 automated tests passing 100%** (`python -m pytest`).

## 12. Phase 01D: Intelligent Video-to-3D Reconstruction & Motion Trajectory Integration
- **Multi-Format Video Decoding:** High-framerate stream decoding (`.mp4`, `.mov`, `.avi`, `.webm`, `.mkv`) with microsecond timestamp fidelity ($t = \text{frame\_idx} / \text{fps}$) and stream property extraction (`VideoMetadata`).
- **Multi-Criteria Intelligent Keyframe Selection:** Real-time frame filtering based on modified Laplacian variance sharpness ($\sigma^2(\nabla^2 I) \ge 20.0$), luminance exposure bounds, perceptual 64-bit dHash distance, and feature baseline displacement ($\ge 15.0\text{px}$). Demonstrably eliminates motion blur and redundant stationary frames.
- **Temporal Target Object Tracking:** `VideoTargetTracker` (implementing `ObjectTracker`) using forward-backward Lucas-Kanade optical flow (`cv2.calcOpticalFlowPyrLK`), scale drift auditing, and occlusion interval detection.
- **Mixed Modality Support:** Unifies continuous video recordings with high-resolution close-up photographs into a cohesive keyframe sequence.
- **Production Video CLI:** `scripts/reconstruct_video.py` supports quality profiles (`QUICK`, `STANDARD`, `PROFESSIONAL`), target prompts, SfM engines, and headless Blender validation.
- **Automated Test Expansion:** **147 automated tests passing 100%** (`python -m pytest`).

## 13. Phase 01E: Hybrid AI Reconstruction (Photogrammetry + Neural Generative Prior Fusion)
- **Generative Neural Priors:** Ingestion of pretrained TripoSR neural triplane models to synthesize complete volumetric geometric priors from reference views without network dependencies.
- **Metric $\mathrm{Sim}(3)$ 7-DoF Spatial Alignment:** Coarse-to-fine registration computing bounding box scaling, centroid translation, and rigid $\mathrm{SE}(3)$ point-to-point ICP with $k$-d tree nearest neighbor lookup.
- **Selective Occlusion Completion:** Distance-based proximity masking identifying unobserved physical surfaces and stitching generative patches with seamless boundary snapping.
- **Absolute Ground Truth Preservation:** Guarantees **zero geometric distortion** on verified photogrammetric surfaces ($\text{Chamfer error} \equiv 0.000000$).
- **Surface-Level Provenance Tracking:** Explicit false-color vertex color encoding: Observed (Green), Interpolated (Yellow), and AI Estimated (Cyan/Blue).
- **Protocol Safety & Incompatibility Rejection:** Mandatory user consent enforcement (`--consent-approximate-completion`) and geometric discrepancy auditing rejecting incompatible generative priors.
- **Headless Blender 4.2 LTS Verification:** Generates native `.blend` scenes and diagnostic false-color provenance viewport renders (`provenance_render.png`).
- **Automated Test Expansion:** **158 automated tests passing 100% in 338.08s** (`python -m pytest`).

## 14. Phase 01F: Advanced Geometry Processing, Watertight Manifold Repair & PBR Material Estimation
- **Topological Defect Auditing & Manifold Repair:** Detects non-manifold edges, non-manifold vertices, open boundary loops, zero-area degenerate triangles, and Euler characteristic $\chi = V - E + F$; heals small boundary loops ($\le 35$ vertices) while preserving intentional physical openings (`TopologyRepairer`).
- **Curvature-Aware Multi-LOD Decimation:** Produces discrete Level of Detail hierarchies (LOD0 through LOD4) using Quadric Error Metric (QEM) decimation with KDTree color/attribute transfer and Chamfer error tracking (`LODGenerator`).
- **Hybrid Compatibility & Excessive Completion Remediations:** Robust aspect ratio and scale-normalized residual checks correctly rejecting incompatible priors in alignment Step 3; flags assets with $> 70\%$ AI-estimated surfaces.
- **PBR Material Estimation & Seam Harmonization:** Estimates Albedo, Tangent-Space Normal, Roughness, Metallic, Ambient Occlusion, and 2D Provenance Maps; feathers transition seams across hybrid boundaries (`PBREstimator`).
- **Headless Blender 4.2 LTS Ingestion:** Generates verified native `.blend` files with Principled BSDF node networks and renders studio viewport previews.
- **Automated Test Expansion:** **169 automated tests passing 100% in 348.85s** (`python -m pytest`).

## 15. Phase 01G: Reconstruction Accuracy Benchmarking Against Ground-Truth CAD Geometry
- **Calibrated Reference CAD Models:** Sealed ground-truth models with physical measurement tolerances: Calibrated 16.0 mm D6 Dice (Mitutoyo Caliper $\pm 0.02\text{mm}$), Tactical Flashlight (Manufacturer Technical Blueprint), and Scandinavian Modern Chair (Architectural Parametric CAD).
- **Scale-Invariant 3D Metric Engine:** Rotation-invariant radial RMS scale alignment and rigid point-to-point ICP via `scipy.spatial.cKDTree` (100% CPU, pure NumPy/SciPy). Computes symmetric Chamfer distance (partitioning observed vs AI-estimated regions), 95th-percentile Hausdorff distance ($H_{95}$), Precision/Recall/$F_1$ across distance thresholds $\tau \in \{1\%, 2\%, 5\%\}$, and physical dimensional bounding errors ($\Delta X, \Delta Y, \Delta Z, \Delta\text{diag}\%$) invariant to 3D orientation.
- **2D Photometric & Consistency Evaluator:** Orthographic silhouette rasterization with binary mask IoU, PSNR, SSIM, and photographic texture coverage %.
- **Multi-Modal Comparative Benchmarking:** Fresh comparative executions across all 5 modalities (Single-Image AI, Multi-View Photogrammetry, Video-to-3D, Hybrid AI, and Optimized Production Assets) plus system boundary failure cases (stationary video zero-parallax, motion blur, and incompatible generative prior rejection).
- **Automated Test Expansion:** **183 automated tests passing 100% in 352.65s** (`python -m pytest`).

## 16. Quickstart & CLI Execution
Execute Phase 01G multi-modal accuracy benchmarking against ground-truth CAD:
```bash
python scripts/benchmark_accuracy.py --sample-count 6000
```

Optimize any 3D reconstructed mesh (topology repair, multi-LOD, and PBR baking):
```bash
python scripts/optimize_asset.py --input artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb --output artifacts/phase01f/dice_optimized --lods --bake-pbr
```

Execute complete hybrid AI reconstruction (photogrammetry + generative completion):
```bash
python scripts/reconstruct_hybrid.py --input datasets/real_multiview/dice --output artifacts/phase01e/dice_hybrid --consent-approximate-completion --device cpu
```

Execute complete 3D reconstruction directly from a video recording:
```bash
python scripts/reconstruct_video.py --input datasets/videos/dice_orbital.mp4 --output artifacts/phase01d/dice_video --profile STANDARD --device cpu
```

Execute complete textured 3D reconstruction from multi-view photographs:
```bash
python scripts/reconstruct_textured.py --input datasets/real_multiview/dice --output artifacts/phase01c7/dice_textured --texture-res 1024 --device cpu
```

Execute dense 3D reconstruction and surface mesh generation from multi-view photographs:
```bash
python scripts/reconstruct_dense.py --input datasets/real_multiview/dice --output artifacts/dense/dice --device cpu
```

Execute multi-view Structure-from-Motion (SfM) camera pose estimation:
```bash
python scripts/reconstruct_sparse.py --input datasets/multiview/flashlight/images --output artifacts/phase01c5/flashlight_sfm --engine pycolmap --device cpu
```

Audit an evidence collection or single image with the Phase 01C.4 CLI:
```bash
python scripts/analyze_evidence.py --input datasets/custom/flashlight/ --profile STANDARD --output artifacts/phase01c4/audit/
```

Segment an object with SAM 2.1 Tiny and compare across models:
```bash
python scripts/segment_object.py --input "datasets/custom/flashlight/images (4).jpg" --output "artifacts/phase01c3b/flashlight" --bbox "0.16,0.0,0.84,1.0" --model "sam2.1-t" --compare-models
```

Analyze an object photograph for detection, understanding, components, and capture guidance:
```bash
python scripts/analyze_object.py --input "datasets/test_suite_phase01c2/01_flashlight.jpg" --output "artifacts/phase01c2/01_flashlight" --device cpu --query "flashlight,lens,grip,strap"
```

Reconstruct any 2D image into an optimized 3D mesh with Blender validation and perspective renders:
```bash
python scripts/reconstruct.py --input datasets/custom/flashlight/"images (4).jpg" --output artifacts/phase01b/flashlight --profile FAST_LOW_VRAM --render-views --validate-blender
```

Execute full-stack web application development launcher:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev_start.ps1
```

Or run individual services:
```bash
# 1. FastAPI Gateway (Port 8000)
uvicorn apps.api.main:app --reload --port 8000

# 2. Celery Reconstruction Worker
celery -A apps.worker.celery_app worker -l info

# 3. Next.js 15 Web Application (Port 3000)
cd apps/web && npm run dev
```

Execute full automated test suite (207 tests):
```bash
python -m pytest
```
