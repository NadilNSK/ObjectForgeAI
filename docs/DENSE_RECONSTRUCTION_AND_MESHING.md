# Dense 3D Reconstruction and Surface Meshing Guide
## ObjectForge AI Engineering Reference (Phase 01C.6)

---

## 1. Overview

ObjectForge AI converts registered multi-view photographs and estimated camera poses into production-grade 3D digital assets. Phase 01C.6 introduces the dense reconstruction and surface meshing layer.

---

## 2. Mathematical & Algorithmic Foundations

### 2.1 Baseline Parallax Filtering
For any pair of calibrated cameras with optical center positions $C_1, C_2$ and forward optical axis unit vectors $v_1, v_2$:
$$\cos(\theta) = \frac{v_1 \cdot v_2}{\|v_1\| \|v_2\|}$$
Viable baseline pairs for dense stereopsis satisfy:
$$5^\circ \le \theta \le 65^\circ$$
Pairs outside this envelope (either too close to provide depth triangulation or too oblique to correlate textures) are pruned.

### 2.2 Metric Epipolar Rectification & StereoSGBM
Given intrinsic camera matrices $K_1, K_2$ and relative pose $(R_{rel}, t_{rel})$:
$$R_{rel} = R_2 R_1^\top, \quad t_{rel} = t_2 - R_{rel} t_1$$
`cv2.stereoRectify` computes rectification rotations $R_{rect1}, R_{rect2}$ and projection matrices $P_1, P_2$ such that corresponding epipolar lines become horizontally collinear.
Disparity $d(x, y)$ is computed using Semi-Global Block Matching (StereoSGBM) with 3-way dynamic programming optimization.

### 2.3 3D Metric Reprojection & Perspective Matrix $Q$
The disparity-to-depth mapping matrix $Q$ transforms $[x, y, d(x, y)]^\top$ into rectified camera coordinates:
$$\begin{bmatrix} X_{rect} \\ Y_{rect} \\ Z_{rect} \\ W \end{bmatrix} = Q \begin{bmatrix} x \\ y \\ d(x, y) \\ 1 \end{bmatrix}, \quad P_{cam1} = \begin{bmatrix} X_{rect}/W \\ Y_{rect}/W \\ Z_{rect}/W \end{bmatrix}$$
Transforming back to world coordinates:
$$P_{world} = R_1^\top (R_{rect1}^\top P_{cam1} - t_1)$$

### 2.4 Spatial Voxel Grid Downsampling
Point clouds from multiple stereo baselines are quantized onto a 3D uniform spatial voxel grid with cell dimension $\Delta$:
$$v(x, y, z) = \left(\left\lfloor \frac{x}{\Delta} \right\rfloor, \left\lfloor \frac{y}{\Delta} \right\rfloor, \left\lfloor \frac{z}{\Delta} \right\rfloor\right)$$
All 3D points falling within voxel $v$ are averaged into a single representative vertex with averaged RGB color.

### 2.5 Local PCA Surface Normal Estimation
For each vertex $p$, its $k$-nearest spatial neighbors $\mathcal{N}(p)$ form local covariance matrix $C$:
$$C = \frac{1}{k} \sum_{q \in \mathcal{N}(p)} (q - \bar{p})(q - \bar{p})^\top$$
The eigenvector corresponding to the smallest eigenvalue of $C$ defines the unoriented surface normal $n$. Normal orientation is disambiguated by ensuring line-of-sight pointing towards the recording camera centers $C_{cam}$:
$$\text{if } n \cdot (C_{cam} - p) < 0 \implies n \leftarrow -n$$

### 2.6 Surface Meshing: Screened Poisson & Delaunay Fallback
- **Screened Poisson Meshing (`pycolmap.poisson_meshing`):** Solves an indicator function $\chi$ whose gradient best matches the oriented vector field $V$:
  $$\min_\chi \int \|\nabla \chi - V\|^2 + \lambda \sum_{p \in P} (\chi(p) - 0.5)^2$$
- **Delaunay Tetrahedralization Fallback:** When points are open, sparse, or noisy, convex hull / 3D Delaunay triangulation is used to produce an indexed polygon mesh.

### 2.7 Headless Blender 4.2 LTS Ingestion & Verification
Exported `.glb` meshes are validated by spawning headless Blender:
```bash
blender.exe --background --python-expr "
import sys, bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=r'<path_to_glb>')
# verifies polygon objects, counts vertices/faces, renders viewport preview
"
```
