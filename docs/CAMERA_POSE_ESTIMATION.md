# Camera Pose Estimation & Structure-from-Motion (SfM) Architecture

## 1. Overview & Theoretical Framework

Structure-from-Motion (SfM) is the photogrammetric process of simultaneously estimating three-dimensional geometry (scene structure) and camera positions/orientations (camera motion) from a sequence of overlapping two-dimensional photographs.

In ObjectForge AI, camera pose estimation operates as the foundational geometric transformation separating 2D image-space evidence from 3D metric reconstruction space.

```
+-------------------------------------------------------+
|          Multi-View Photographs / Video Frames        |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
|  SIFT Feature Extraction & Foreground Mask Filtering  |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
|   Pairwise Exhaustive Matching & Epipolar Geometry    |
|       (RANSAC Fundamental Matrix / Lowe's 0.75)       |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
|   Two-View Epipolar Initialization & Parallax Audit   |
|         (H/F inlier ratio < 0.88, Cheirality Z > 0)   |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
| Incremental Resectioning (PnP-RANSAC) & Triangulation |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
| Global Bundle Adjustment (Ceres Solver Optimization)  |
+-------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------+
|   Calibrated CameraPoses, CoverageReport & Sparse PLY |
+-------------------------------------------------------+
```

---

## 2. Geometric Coordinate Conventions

ObjectForge AI standardizes on the OpenCV / Computer Vision coordinate convention:
- **Origin:** Camera optical center $\mathbf{C}$.
- **$\mathbf{X}$-axis:** Rightwards along image sensor.
- **$\mathbf{Y}$-axis:** Downwards along image sensor.
- **$\mathbf{Z}$-axis:** Forward into the scene along optical principal axis (depth $> 0$).

### 2.1 Perspective Projection Model
Given a 3D world coordinate $\mathbf{X}_w = [X_w, Y_w, Z_w]^T$, the 2D projected pixel location $\mathbf{x} = [u, v]^T$ is:

$$\mathbf{x} \sim \mathbf{K} [\mathbf{R} \mid \mathbf{t}] \begin{bmatrix} \mathbf{X}_w \\ 1 \end{bmatrix}$$

Where:
- $\mathbf{K}$ is the $3 \times 3$ intrinsic camera calibration matrix:
  $$\mathbf{K} = \begin{bmatrix} f_x & 0 & c_x \\ 0 & f_y & c_y \\ 0 & 0 & 1 \end{bmatrix}$$
- $\mathbf{R} \in \mathrm{SO}(3)$ is the $3 \times 3$ world-to-camera rotation matrix.
- $\mathbf{t} \in \mathbb{R}^3$ is the 3D translation vector.
- Camera center in world space is $\mathbf{C} = -\mathbf{R}^T \mathbf{t}$.

---

## 3. Subsystem Architecture

### 3.1 Dual-Engine Architecture
ObjectForge AI deploys a dual-engine redundant architecture:

1. **PyCOLMAP Engine (`ColmapAdapter`):**
   - Implements native C++ bindings for the industry-standard COLMAP reconstruction library.
   - SIFT CPU feature extraction using multi-threaded octave pyramids.
   - Exact epipolar matching with spatial indexing and correspondence graph caching.
   - Non-linear Levenberg-Marquardt bundle adjustment using the Google Ceres Solver.
   - Configured with `min_model_size = 3` to ensure partial multi-view sets are preserved rather than silently discarded.

2. **OpenCV SfM Engine (`OpenCVSfMEngine`):**
   - Zero-dependency pure-Python + OpenCV reference implementation.
   - Operates identically on any platform without requiring compiled COLMAP binaries.
   - Recovers Essential Matrix $\mathbf{E} = \mathbf{K}^T \mathbf{F} \mathbf{K}$ from 2D correspondences.
   - Triangulates 3D points using Direct Linear Transform (DLT) with SVD.
   - Incremental resectioning via Perspective-n-Point RANSAC (`cv2.solvePnPRansac`).

---

## 4. Parallax Verification & Phase 01C.4 Guidance Corrections

A critical photogrammetric requirement is sufficient spatial baseline parallax. Pure optical rotation of a camera around its nodal center produces zero geometric parallax:

$$\mathbf{x}' \sim \mathbf{H} \mathbf{x} \quad \text{where } \mathbf{H} = \mathbf{K} \mathbf{R} \mathbf{K}^{-1}$$

Under pure rotation, 3D depth cannot be triangulated, causing epipolar failure.

### Parallax Verification Metric
During two-view initialization, candidate pairs are evaluated against both the Fundamental Matrix $\mathbf{F}$ (epipolar model) and Homography $\mathbf{H}$ (planar / zero-baseline model):

$$\mathcal{P}_{\text{parallax}} = \frac{N_{\text{inliers}}(\mathbf{H})}{N_{\text{inliers}}(\mathbf{F})}$$

- If $\mathcal{P}_{\text{parallax}} \ge 0.88$: the pair is flagged as planar or zero-parallax rotation and rejected as an initial reconstruction pair.
- If $\mathcal{P}_{\text{parallax}} < 0.88$: verified spatial parallax is confirmed, permitting reliable 3D triangulation.

In Phase 01C.5, the capture guidance engine (`engines/evidence/guidance_engine.py`) and readiness assessor (`engines/evidence/readiness_assessor.py`) were corrected to explicitly advise users on translating their camera position along an orbital arc ($5-10\text{ cm}$ or $10-15^\circ$ baseline) rather than pivoting in place.

---

## 5. Domain Contracts & Artifact Serialization

All camera pose data is serialized strictly conforming to domain contracts in `packages/contracts/models.py`:

```json
{
  "evidence_id": "view_000.png",
  "rotation_matrix": [
    [0.9998, 0.0012, -0.0185],
    [-0.0015, 0.9999, -0.0014],
    [0.0185, 0.0014, 0.9998]
  ],
  "translation_vector": [-0.0452, 0.0128, 3.5981],
  "focal_length_pixels": 960.0,
  "principal_point": [400.0, 400.0],
  "reprojection_error_pixels": 1.398,
  "matched_features_count": 416
}
```

Coverage is summarized via `CoverageReport`:
```json
{
  "registered_views_count": 6,
  "unregistered_views_count": 10,
  "estimated_coverage_percent": 37.5,
  "missing_viewpoint_angles": ["peripheral_angles"],
  "is_reconstruction_ready": false
}
```

The resulting sparse point cloud is exported in standard ASCII Polygon File Format (`.ply`), ready for downstream dense reconstruction (Phase 01C.6).
