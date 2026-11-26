# UV Mapping and Multi-View Texture Reconstruction Reference

**ObjectForge AI — Core Photogrammetric and Graphics Engineering Specification**  
**Module:** `engines.texture`  

---

## 1. Overview

Reconstructing accurate textures from multi-view photographs requires transforming irregularly distributed 2D optical observations into a unified, non-overlapping, contiguous 2D texture parameterization (UV mapping) defined over a 3D polygonal surface mesh.

This document details the mathematical formulations, optical projections, view selection heuristics, affine rasterization algorithms, and PBR material baking pipelines implemented in ObjectForge AI.

---

## 2. UV Parameterization and Atlas Layout

A 3D surface mesh $\mathcal{M} = (\mathcal{V}, \mathcal{F})$ is parameterized by assigning each vertex or face corner a 2D coordinate $\mathbf{u} = (u, v) \in [0, 1]^2$.

### 2.1 Headless Blender Smart UV Projection
The primary unwrapper uses headless Blender 4.2 LTS:
$$\text{bpy.ops.uv.smart\_project}(\text{angle\_limit}=66.0^{\circ}, \text{island\_margin}=0.02)$$
- **Angle Limit ($66.0^{\circ}$):** Faces with adjacent dihedral normal angles greater than $66^{\circ}$ are split into separate UV charts to avoid extreme texture stretching.
- **Island Margin ($0.02$):** A minimum spacing of $2\%$ between charts prevents texture bleeding across distinct mesh regions during mipmapping and bilinear sampling.
- **Non-Overlapping Guarantees:** Ensures each face maps to a unique region of the texture atlas, allowing unambiguous photographic projection.

### 2.2 Conformal Box / Tri-Planar Fallback
When headless Blender is not available, a robust, pure-Python conformal box unwrapper is deployed:
1. For each face $f_i$ with normal $\mathbf{n}_i = (n_x, n_y, n_z)$, the dominant Cartesian axis is selected:
   $$k = \arg\max_{c \in \{x, y, z\}} |n_c|$$
2. The 3D coordinates $(x, y, z)$ of vertices in face $f_i$ are projected onto the orthogonal 2D plane:
   - If $+X$: $(v, w) = (y, z)$
   - If $-X$: $(v, w) = (-y, z)$
   - If $+Y$: $(v, w) = (x, z)$
   - If $-Y$: $(v, w) = (-x, z)$
   - If $+Z$: $(v, w) = (x, y)$
   - If $-Z$: $(v, w) = (x, -y)$
3. Each of the 6 canonical cube faces is assigned a distinct quadrant in the UV atlas with safety margins $[0.02, 0.98]$ to prevent texture bleed.

---

## 3. Optical Multi-View Projection & Visibility

Given a set of registered camera poses $\{\mathcal{P}_j\}_{j=1}^M$, where each pose consists of rotation matrix $\mathbf{R}_j \in SO(3)$, translation vector $\mathbf{t}_j \in \mathbb{R}^3$, focal length $f_j$, and principal point $\mathbf{c}_j = (c_{x, j}, c_{y, j})$:

### 3.1 Camera Center in World Coordinates
$$\mathbf{C}_j = -\mathbf{R}_j^T \mathbf{t}_j$$

### 3.2 Cheirality and Angle of Incidence
For each mesh face $f_i$ with centroid $\mathbf{X}_i \in \mathbb{R}^3$ and outward surface normal $\mathbf{N}_i$:
1. **Ray from Camera to Face:**
   $$\mathbf{d}_{ij} = \mathbf{X}_i - \mathbf{C}_j, \quad d_{ij} = \|\mathbf{d}_{ij}\|, \quad \hat{\mathbf{d}}_{ij} = \frac{\mathbf{d}_{ij}}{d_{ij}}$$
2. **Angle of Incidence (Cosine Weight):**
   $$\cos(\theta_{ij}) = -\mathbf{N}_i \cdot \hat{\mathbf{d}}_{ij}$$
   A face is rejected as back-facing if $\cos(\theta_{ij}) \le \cos(75^{\circ}) \approx 0.2588$.
3. **Cheirality Constraint (In Front of Sensor):**
   $$\mathbf{X}_{cam, ij} = \mathbf{R}_j \mathbf{X}_i + \mathbf{t}_j$$
   $$z_{cam, ij} > 0.05 \text{ meters}$$
4. **Camera Sensor Projection:**
   $$u_{ij} = f_j \frac{x_{cam, ij}}{z_{cam, ij}} + c_{x, j}, \quad v_{ij} = f_j \frac{y_{cam, ij}}{z_{cam, ij}} + c_{y, j}$$
   Sensor boundary margin: $0.02 W_{img} \le u_{ij} \le 0.98 W_{img}$ and $0.02 H_{img} \le v_{ij} \le 0.98 H_{img}$.
5. **Foreground Mask Verification:**
   If a foreground segmentation mask $\mathbf{M}_j$ is provided, $(u_{ij}, v_{ij})$ is sampled:
   $$\mathbf{M}_j(\lfloor v_{ij} \rfloor, \lfloor u_{ij} \rfloor) > 20$$

### 3.3 Continuous Quality Weighting
For all visible camera-face pairs:
$$w_{ij} = \frac{\cos(\theta_{ij})}{\max(d_{ij}, 0.2)^2}$$
The optimal camera $j^*(i)$ for face $f_i$ is:
$$j^*(i) = \arg\max_j w_{ij}$$

---

## 4. Sub-Patch Triangle Rasterization and Gutter Padding

### 4.1 Local Affine Warp
For each face $f_i$ mapped to source camera $j^*(i)$:
1. 3D vertices $\mathbf{v}_0, \mathbf{v}_1, \mathbf{v}_2$ are projected onto source photograph $I_j$ to obtain source image triangle $T_{src} = \{\mathbf{p}_0, \mathbf{p}_1, \mathbf{p}_2\}$.
2. The UV atlas coordinates are converted to pixel coordinates:
   $$u_{px} = u \cdot (W_{tex} - 1), \quad v_{px} = (1 - v) \cdot (H_{tex} - 1)$$
   Yielding destination triangle $T_{dst} = \{\mathbf{q}_0, \mathbf{q}_1, \mathbf{q}_2\}$.
3. To achieve millisecond execution speeds on CPU, rasterization is localized to the destination triangle bounding box:
   $$[x_{min}, y_{min}, w, h] = \text{boundingRect}(T_{dst})$$
4. The $2 \times 3$ affine transformation matrix $\mathbf{A}$ mapping $T_{src} \to T_{dst, local}$ is calculated via `cv2.getAffineTransform`.
5. The local patch is warped via `cv2.warpAffine` and composited onto the UV atlas with a convex polygon mask (`cv2.fillConvexPoly`).

### 4.2 Exposure Balancing Across Cameras
Different cameras or lighting angles can cause abrupt brightness stepping across seam boundaries.
Relative luminance gain $g_j$ is computed for each camera:
$$\bar{L}_j = \frac{1}{|I_j|} \sum_{\mathbf{p}} \text{Luminance}(I_j(\mathbf{p}))$$
$$g_j = \text{clip}\left(\frac{\frac{1}{M} \sum_{k} \bar{L}_k}{\max(\bar{L}_j, 10.0)}, 0.8, 1.25\right)$$
Source patches are scaled by $g_j$ during rasterization.

### 4.3 Morphological Gutter Padding (Dilation & Inpainting)
To eliminate dark seam bleeding when 3D engines generate lower mipmap levels:
1. A binary coverage mask tracks all rasterized face pixels.
2. Inpainting via Telea's algorithm (`cv2.inpaint(radius=5)`) fills atlas gutters with seamless edge colors.

---

## 5. PBR Material Generation and Export

From the reconstructed photographic albedo atlas, the pipeline extracts:
1. **Albedo Map (`albedo.png`):** Unoccluded, exposure-balanced surface diffuse reflectance.
2. **Tangent-Space Normal Map (`normal.png`):** High-frequency surface relief derived via Sobel luminance gradient filters:
   $$\nabla_x = \text{Sobel}_x(L), \quad \nabla_y = \text{Sobel}_y(L)$$
   $$\mathbf{n} = \text{normalize}(-\nabla_x, -\nabla_y, 1.0)$$
   $$N_{RGB} = \text{uint8}\left(\frac{\mathbf{n} + 1.0}{2.0} \times 255\right)$$
3. **Roughness Map (`roughness.png`):** High-light modulated roughness map ensuring diffuse areas remain matte ($0.75$) while specular highlights exhibit low roughness ($0.30$).

Assets are exported in glTF 2.0 (`.glb`), Wavefront (`.obj`/`.mtl`), and native `.blend` files with Principled BSDF shader networks.
