# Phase 01C.5 — Multi-View Camera Pose Estimation and Sparse Point Cloud Plan

## 1. Context & Architectural Mandate

Structure-from-Motion (SfM) is the foundational geometric bridge in ObjectForge AI's physical reconstruction pipeline. Prior phases delivered:
- Phase 01C.1: Web application architecture and contracts.
- Phase 01C.2: Object recognition, semantic understanding, and bounding box localization.
- Phase 01C.3 / 01C.3B: Interactive SAM2 / FastSAM object segmentation, GrabCut fallback, and transparency extraction.
- Phase 01C.4: Multi-view evidence analysis, covisibility graphs, and spatial capture guidance.

Phase 01C.5 transitions from 2D image analysis into calibrated 3D projective space. It consumes multi-view photographs (or extracted keyframes) of physical objects, tracks scale-invariant visual features, determines relative 6DoF camera poses ($[\mathbf{R} \mid \mathbf{t}]$) and camera intrinsics ($\mathbf{K}$), triangulates 3D points, executes global bundle adjustment, and produces metric sparse 3D point clouds (`.ply`).

---

## 2. Technical Stack Selection & Hardware Compatibility

### 2.1 Permissive Licensing & Dependency Selection
- **Primary Engine:** `pycolmap` (version 4.2.1, BSD-3-Clause permissive license).
  - Selected for mathematical rigor, robust epipolar filtering, Ceres Solver bundle adjustment, and native C++ performance.
  - Windows x64 Python 3.14 compatible wheel installed and validated.
- **Secondary Engine (Redundancy / Fallback):** `OpenCVSfMEngine` (Apache 2.0 / BSD license).
  - Zero-dependency pure-Python + OpenCV SfM pipeline implementing two-view epipolar initialization, Cheirality positive depth checks, and PnP-RANSAC incremental resectioning.
  - Ensures complete operational independence if PyCOLMAP encounters edge-case native crashes or unsupported platforms.

### 2.2 Hardware Constraints
- Strict CPU multi-threading support via OpenMP and Ceres CPU threads.
- Honest hardware reporting: all benchmarks and metadata report `device: cpu` accurately without fabricating GPU acceleration.
- Peak memory footprint constrained to $< 100\text{ MB RAM}$ on 16-view sequences ($800 \times 800$ resolution).

---

## 3. Core Subsystems & Algorithmic Implementation

### 3.1 SIFT Feature Extraction & Epipolar Matching
1. **Feature Extraction:**
   - Scale-Invariant Feature Transform (SIFT) extracting up to 2,048 robust keypoints per view.
   - Optional foreground mask filtering: keypoints outside the object silhouette are suppressed, preventing background clutter from corrupting camera registration.
2. **Exhaustive Matching with Geometric Verification:**
   - Pairwise SIFT descriptor matching with Lowe's ratio test ($0.75$).
   - Epipolar geometry verification estimating Fundamental Matrix $\mathbf{F}$ via RANSAC with symmetric epipolar distance thresholding ($4.0\text{px}$).

### 3.2 Two-View Epipolar Initialization
- Pair selection evaluates all candidate pairs for baseline baseline parallax.
- Planar homography ratio verification:
  $$\frac{N_{\text{inliers}}(H)}{N_{\text{inliers}}(F)} < 0.88$$
- Essential Matrix $\mathbf{E} = \mathbf{K}^T \mathbf{F} \mathbf{K}$ decomposition into 4 candidate rotation/translation solutions.
- Cheirality condition verification: triangulates 3D points and selects the hypothesis maximizing points in front of both camera focal planes ($Z > 0$).

### 3.3 Incremental Resectioning, Triangulation & Bundle Adjustment
- Resectioning: Iteratively registers remaining unregistered camera viewpoints via Perspective-n-Point (PnP) RANSAC against existing 3D point correspondences.
- Multi-view triangulation: Triangulates new feature tracks using DLT (Direct Linear Transform).
- Bundle adjustment: Jointly minimizes reprojection error across all registered cameras and 3D points:
  $$\min_{\mathbf{R}_i, \mathbf{t}_i, \mathbf{X}_j} \sum_{i} \sum_{j} \rho\left(\|\mathbf{x}_{ij} - \pi(\mathbf{K}_i [\mathbf{R}_i \mid \mathbf{t}_i] \mathbf{X}_j)\|^2\right)$$

---

## 4. Contract Conformance & Schema Updates

Extended domain contracts in `packages/contracts/models.py`:
- `CameraPose`: Formatted with $3 \times 3$ rotation matrix, 3D translation vector, focal length, principal point, reprojection error, and matched features.
- `CoverageReport`: Formatted with registered view count, unregistered view count, estimated coverage percentage ($0-100\%$), missing viewpoint sectors, and boolean readiness flag.
- `SparsePoint`: Represents 3D coordinate $(X, Y, Z)$, RGB color $(R, G, B)$, reprojection error, and track length.
- `SparseReconstructionResult`: Consolidated manifest encapsulating status, view counts, point cloud size, mean reprojection error, memory usage, timing, and artifact paths.

Total JSON schemas exported: **44 schemas**.

---

## 5. Verification Strategy & Acceptance Criteria

1. **Diverse Physical Object Testing:**
   - Object 1: Tactical Flashlight (metallic, cylindrical, anisotropic features).
   - Object 2: Armchair (fabric, multi-facet geometric structure).
2. **Unsuitable Evidence Handling:**
   - Single-view input: clean exit with status `FAILED`, 0 registered views, explicit diagnostic reason.
   - Disjoint views: clean exit with status `FAILED`, 0 registered views, no unhandled exceptions.
3. **Automated Test Coverage:**
   - Preserve all 87 baseline tests from Phase 01C.4 with zero regressions.
   - Author comprehensive unit tests (`tests/unit/test_photogrammetry.py`) and integration tests (`tests/integration/test_sparse_reconstruction.py`).
   - Achieve 100% test pass rate across $\ge 100$ total automated tests.
