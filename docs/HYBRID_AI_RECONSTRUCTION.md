# ObjectForge AI — Hybrid AI Reconstruction Engine
## Mathematical Formulation, Registration Theory, and Surface Provenance Attribution

**Document Version:** 1.0.0  
**Target Systems:** Photogrammetry + TripoSR Fusion Engine  
**Release Phase:** Phase 01E  

---

## 1. Introduction & Motivation

Structure-from-Motion (SfM) and Multi-View Stereo (MVS) provide geometrically rigorous, metric reconstructions of real-world physical objects. However, physical capture pipelines suffer from inherent observational constraints:
- Turntable-resting objects possess completely unobserved base planes.
- Self-occluding structures (e.g., handles, underside cavities, concave geometry) receive insufficient camera parallax or photographic visibility.
- Dense photogrammetric point clouds leave open boundaries, non-manifold edges, or truncated geometry.

Conversely, deep single-view 3D neural reconstruction networks (such as TripoSR) leverage massive shape priors to synthesize complete, closed topologies. However, neural priors lack absolute metric scale, tend to smooth fine surface relief, and halluncinate unobserved surfaces without physical ground truth.

**Hybrid AI Reconstruction** in ObjectForge AI fuses both methodologies into a unified, physically grounded representation that:
1. Retains verified photogrammetric measurements with **zero geometric distortion**.
2. Seamlessly completes missing surfaces using neural generative shape priors.
3. Quantifies and visually distinguishes observed evidence from AI estimates.

---

## 2. Mathematical Formulation

### 2.1 Metric $\mathrm{Sim}(3)$ Spatial Registration

Let $\mathcal{M}_{\text{photo}} = (V_{\text{photo}}, F_{\text{photo}})$ represent the verified photogrammetric mesh, and let $\mathcal{M}_{\text{prior}} = (V_{\text{prior}}, F_{\text{prior}})$ denote the raw generative prior mesh synthesized in normalized canonical object coordinates.

To bring $\mathcal{M}_{\text{prior}}$ into metric alignment with $\mathcal{M}_{\text{photo}}$, we solve for a 7-Degree-of-Freedom similarity transformation $T \in \mathrm{Sim}(3)$:

$$T(p) = s R p + t, \quad s \in \mathbb{R}^+, \; R \in \mathrm{SO}(3), \; t \in \mathbb{R}^3$$

#### Step 1: Principal Bounding & Centroid Initialization
The initial scale factor $s_0$ and translation vector $t_0$ are computed from the bounding extents and centroids of the meshes:

$$s_0 = \frac{\|\max(V_{\text{photo}}) - \min(V_{\text{photo}})\|_2}{\|\max(V_{\text{prior}}) - \min(V_{\text{prior}})\|_2}$$

$$t_0 = \frac{1}{|V_{\text{photo}}|}\sum_{u \in V_{\text{photo}}} u - \frac{s_0}{|V_{\text{prior}}|}\sum_{v \in V_{\text{prior}}} v$$

The scaled and translated prior vertices are initialized as:

$$V_{\text{prior}}^{(0)} = s_0 V_{\text{prior}} + t_0$$

#### Step 2: Rigid $\mathrm{SE}(3)$ Point-to-Point Iterative Closest Point (ICP)
With metric scale $s_0$ locked to prevent dimensional collapse, we refine the rigid alignment $(R, t)$ using point-to-point ICP over sampled surface point sets $\mathcal{P} \subset V_{\text{prior}}^{(0)}$ and $\mathcal{Q} \subset V_{\text{photo}}$:

$$\min_{R \in \mathrm{SO}(3), t \in \mathbb{R}^3} \sum_{i=1}^{N} \left\| R p_i + t - q_{\pi(i)} \right\|_2^2$$

where $\pi(i) = \arg\min_{j} \|p_i - q_j\|_2$ is solved efficiently in $\mathcal{O}(N \log M)$ time using a $k$-d tree (`scipy.spatial.cKDTree`).

The final residual Root Mean Squared Error (RMSE) is evaluated as:

$$\mathrm{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^{N} \| R p_i + t - q_{\pi(i)} \|_2^2}$$

---

## 3. Geometric Compatibility & Incompatibility Auditing

To prevent absurd geometric fusions (e.g., attempting to complete a flashlight using a chair prior), the system audits the alignment residual against the bounding diagonal of the target object:

$$\mathrm{RMSE} \le \gamma \cdot \mathrm{diag}(\mathcal{M}_{\text{photo}})$$

where $\gamma = 0.40$ (configurable via `max_compatible_error_ratio`).
If $\mathrm{RMSE} > \gamma \cdot \mathrm{diag}(\mathcal{M}_{\text{photo}})$, the prior is rejected, the photogrammetric geometry is preserved unmodified, and an incompatibility diagnostic report is returned.

---

## 4. Selective Completion & Boundary Snapping

### 4.1 Unobserved Region Identification
For every vertex $v \in V_{\text{prior}}^{\text{aligned}}$, we evaluate its proximity to the nearest photogrammetric surface vertex:

$$d(v, \mathcal{M}_{\text{photo}}) = \min_{u \in V_{\text{photo}}} \|v - u\|_2$$

A vertex is marked as belonging to an unobserved/missing region if:

$$d(v, \mathcal{M}_{\text{photo}}) > \tau_{\text{dist}}, \quad \tau_{\text{dist}} = \max(0.035 \cdot \mathrm{diag}(\mathcal{M}_{\text{photo}}), 0.005)$$

Faces from the generative prior are retained in the completion submesh $\mathcal{M}_{\text{sub}}$ if at least 2 of their 3 vertices reside in the unobserved zone:

$$F_{\text{sub}} = \left\{ (v_1, v_2, v_3) \in F_{\text{prior}} \mid \sum_{i=1}^3 \mathbb{I}(d(v_i, \mathcal{M}_{\text{photo}}) > \tau_{\text{dist}}) \ge 2 \right\}$$

### 4.2 Seamless Boundary Snapping
To prevent topological tears or seam gaps between the photogrammetric boundary and the neural patch, boundary vertices of $\mathcal{M}_{\text{sub}}$ within a snap tolerance $\tau_{\text{snap}}$ are snapped directly onto the corresponding photogrammetric surface:

$$v_{\text{sub}} \gets \arg\min_{u \in V_{\text{photo}}} \|v_{\text{sub}} - u\|_2 \quad \text{for all } v_{\text{sub}} \text{ with } d(v_{\text{sub}}, \mathcal{M}_{\text{photo}}) < \tau_{\text{snap}}$$

where $\tau_{\text{snap}} = \max(0.07 \cdot \mathrm{diag}(\mathcal{M}_{\text{photo}}), 0.010)$.

---

## 5. Physical Fidelity & Provenance Attribution

### 5.1 Zero Geometric Distortion Guarantee
In accordance with Rule 4 & Rule 10 of `AGENTS.md`, observed photogrammetric vertices are preserved with **zero modification**:

$$V_{\text{hybrid}} = \begin{bmatrix} V_{\text{photo}} \\ V_{\text{sub}} \end{bmatrix}, \quad F_{\text{hybrid}} = \begin{bmatrix} F_{\text{photo}} \\ F_{\text{sub}} + |V_{\text{photo}}| \end{bmatrix}$$

Because $V_{\text{photo}}$ is indexed identically without displacement, the one-sided Chamfer error on observed surfaces is identically zero:

$$\mathcal{L}_{\text{Chamfer}}(V_{\text{photo}}, V_{\text{hybrid}}[0:|V_{\text{photo}}|]) \equiv 0.000000$$

### 5.2 Surface-Level Provenance Color Encoding
Every vertex in the exported hybrid asset is assigned an explicit RGBA color channel representing its physical evidentiary provenance:

| Category | Vertex RGBA | Description |
| :--- | :--- | :--- |
| **Observed Evidence** | `[35, 205, 35, 255]` (Green) | Directly verified by physical multi-view photographic triangulation. |
| **Interpolated Surface** | `[235, 215, 35, 255]` (Yellow) | Photogrammetrically continuous surface between observed vertices. |
| **AI Estimated** | `[0, 160, 255, 255]` (Cyan/Blue) | Generatively synthesized by neural prior to close unobserved gaps. |

---

## 6. Headless Blender 4.2 LTS Verification

Exported assets (`.glb` and `.obj`) are automatically audited by headless Blender:
1. **Scene Generation:** Imports geometry and compiles native `.blend` files with materials and vertex color nodes.
2. **Viewport Shading Render:** Renders a 4-point studio-lit preview.
3. **Provenance Map Render:** Sets vertex color attribute as emissive shader input to produce diagnostic false-color provenance inspection maps (`provenance_render.png`).
