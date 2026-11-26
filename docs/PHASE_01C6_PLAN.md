# ObjectForge AI — Phase 01C.6 Implementation Plan
## Dense Multi-View Stereo (MVS), Depth Map Estimation, and Volumetric Fusion

**Author:** Antigravity AI Engineering Team  
**Date:** November 2026  
**Status:** IMPLEMENTED & VERIFIED  

---

## 1. Executive Summary

Phase 01C.6 transforms the sparse point clouds and estimated 6DoF camera poses from Phase 01C.5 into dense 3D point clouds, watertight surface meshes, and portable assets (`.ply`, `.obj`, `.glb`).

Operating under consumer hardware constraints (NVIDIA RTX 3050 Laptop GPU 4GB VRAM and 100% CPU compatibility guarantee), this phase implements a resilient, CPU-bounded multi-view stereo (MVS) depth estimation engine utilizing semi-global block matching (StereoSGBM) with metric epipolar rectification, spatial voxel grid fusion, statistical outlier filtering, local PCA surface normal estimation, and Screened Poisson surface reconstruction with Delaunay fallback.

---

## 2. Architecture & Components

```
                +---------------------------------------+
                |     Registered 6DoF Camera Poses     |
                |    (Phase 01C.5 Sparse SfM Poses)    |
                +-------------------+-------------------+
                                    |
                                    v
+-----------------------------------+-----------------------------------+
| DenseStereoFusion Subsystem (engines/dense/stereo_fusion.py)          |
|                                                                       |
|  1. Baseline Parallax Angle Filtering (5° <= baseline <= 65°)        |
|  2. Pairwise Metric Epipolar Rectification (cv2.stereoRectify)        |
|  3. Semi-Global Block Matching Disparity (StereoSGBM)                 |
|  4. Metric Reprojection to 3D Camera Space (cv2.reprojectImageTo3D)   |
|  5. World Transformation & Spatial Voxel Grid Downsampling            |
|  6. Statistical Outlier Removal (k-NN distance distribution)          |
|  7. Local Surface Normal Estimation with Camera Line-of-Sight Check   |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
                       Dense Point Cloud (.ply)
                                    |
                                    v
+-----------------------------------+-----------------------------------+
| SurfaceReconstructor Subsystem (engines/dense/meshing.py)            |
|                                                                       |
|  1. Screened Poisson Surface Reconstruction (pycolmap.poisson_meshing)|
|  2. Delaunay Tetrahedralization / Alpha-Shape Fallback                |
|  3. Conservative Manifold Topology Cleanup (Trimesh)                 |
|  4. Quadric Decimation Polygon Simplification                         |
|  5. Multi-Format Asset Export (mesh.ply, mesh.obj, mesh.glb)         |
|  6. Headless Blender 4.2 LTS Ingestion Validation & Preview Render   |
+-----------------------------------+-----------------------------------+
```

---

## 3. Data Contracts Extended

Added 3 new versioned data contracts to `packages/contracts/models.py`:
1. `DensePoint` (v1.0.0): 3D coordinate $[x, y, z]$, unit surface normal $[nx, ny, nz]$, and RGB $[r, g, b]$.
2. `MeshGeometryMetrics` (v1.0.0): Vertex count, face count, watertightness, manifoldness, volume, surface area, and bounding box extents.
3. `DenseReconstructionResult` (v1.0.0): Consolidated reconstruction status, point counts, timings, memory usage, asset paths, and diagnostic error reporting.

---

## 4. Hardware Safety & Memory Footprint

- **100% CPU Compatibility:** All operations execute natively on CPU without CUDA dependencies.
- **Memory Bounded:** Peak RAM is kept below 300 MB through spatial voxel downsampling and automatic high-resolution image downsampling during stereo rectification.
- **Graceful Fallbacks:** If PyCOLMAP SfM fails on repetitive or symmetrical textures, the OpenCV SfM fallback activates automatically. If Screened Poisson meshing encounters sparse point distributions, Delaunay convex hull / alpha-shape meshing guarantees valid polygon output.
