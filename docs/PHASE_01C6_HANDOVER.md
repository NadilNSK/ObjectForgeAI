# Phase 01C.6 Handover — Dense Multi-View Stereo (MVS) & Volumetric Reconstruction

## 1. Executive Summary & Readiness
Phase 01C.5 (*Multi-View Camera Pose Estimation and Sparse Point Cloud*) is **100% COMPLETE** with:
- **101 passing automated tests** with zero regressions.
- Certified CPU-compatible Structure-from-Motion via PyCOLMAP 4.2.1 and zero-dependency OpenCV SfM fallback.
- Exported calibrated camera extrinsics ($[\mathbf{R} \mid \mathbf{t}]$) and intrinsics ($\mathbf{K}$) adhering to the `CameraPose` domain contract.
- Exported metric sparse 3D point clouds (`.ply`) with valid 3D coordinates, RGB colors, and reprojection error statistics.
- Spatial coverage evaluation (`CoverageReport`) identifying registered viewpoints, missing sectors, and overall 360-degree orbital completeness.
- Graceful failure semantics for unsuitable evidence (single-image and disjoint non-overlapping sets).

All prerequisites for **Phase 01C.6 — Dense Multi-View Stereo & Depth Map Estimation** are established and verified.

---

## 2. Upstream Deliverables Available for Phase 01C.6

| Deliverable | Contract / Path | Format / Description |
| :--- | :--- | :--- |
| **Calibrated Camera Poses** | `packages.contracts.models.CameraPose` | $3 \times 3$ Rotation Matrix, $3 \times 1$ Translation Vector, Focal Length ($f_x, f_y$), Principal Point ($c_x, c_y$) |
| **Sparse Point Cloud** | `packages.contracts.models.SparsePoint` | ASCII `.ply` format with 3D coordinates $(X, Y, Z)$ and RGB vertex colors |
| **Spatial Coverage Audit** | `packages.contracts.models.CoverageReport` | Estimated coverage %, missing angle sectors, and readiness flag |
| **Foreground Masks** | `datasets/multiview/<object>/masks/` | Clean binary alpha silhouettes separating foreground from turntable background |
| **COLMAP Native Workspace** | `<out_dir>/colmap_text/` | Standard `cameras.txt`, `images.txt`, `points3D.txt` compatible with COLMAP patch-match stereo |

---

## 3. Scope & Objectives for Phase 01C.6

1. **Multi-View Stereo (MVS) Depth Estimation:**
   - Compute dense per-view depth maps and normal maps from calibrated camera poses.
   - PatchMatch MVS or learning-based dense stereo estimation (e.g., COLMAP Dense MVS, OpenMVS, or lightweight neural depth).
2. **Photometric Depth Consistency & Geometric Verification:**
   - Filter inconsistent depth values across overlapping view frustums (depth map fusion).
   - Ensure boundary edges and thin object features are preserved.
3. **Dense Point Cloud Fusion & Meshing Preparation:**
   - Merge verified depth maps into a dense 3D point cloud with millions of points.
   - Surface normal estimation per dense vertex for downstream Poisson surface reconstruction / screened Poisson meshing.
4. **Hardware Safety & Fallbacks:**
   - Maintain strict CPU fallback operation.
   - Graceful windowing/patch-based processing to remain within consumer memory limits (4 GB VRAM / 8 GB RAM).

---

## 4. Architectural Entry Points & Interfaces

- **CLI Tool:** `scripts/reconstruct_dense.py`
- **Engine Package:** `engines/mvs/` adhering to `packages.contracts.interfaces.DenseReconstructionEngine`
- **Output Artifacts:**
  - Depth maps: `artifacts/reconstructions/<run-id>/depth_maps/`
  - Dense point cloud: `artifacts/reconstructions/<run-id>/dense_point_cloud.ply`
  - Mesh normals: `artifacts/reconstructions/<run-id>/normals.ply`
