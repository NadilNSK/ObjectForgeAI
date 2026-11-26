# ObjectForge AI — Advanced Geometry Processing and PBR Material Estimation
## Topological Manifold Repair, Multi-LOD Decimation, and Physically Based Rendering

**Document Version:** 1.0.0  
**Target Subsystems:** `engines/geometry/` (TopologyRepairer, LODGenerator, PBREstimator, AssetOptimizer)  
**Release Phase:** Phase 01F  

---

## 1. Introduction & Theoretical Background

Raw 3D reconstructions produced by photogrammetric stereo matching (MVS), Poisson surface meshing, or hybrid neural completions often contain geometric and topological artifacts. In production 3D graphics, game engines, and numerical simulations, meshes must adhere to strict **2-manifold** topological standards:
1. Every edge is incident to either exactly one face (boundary edge) or exactly two faces (interior manifold edge).
2. The neighborhood of every vertex is homeomorphic to an open 2D disk or half-disk.
3. Faces do not exhibit self-intersections or degenerate zero areas.

Phase 01F implements an automated geometry repair, multi-resolution Level of Detail (LOD), and PBR material synthesis engine designed to convert raw meshes into clean, portable, game-ready assets.

---

## 2. Topological Auditing & Controlled Manifold Repair

### 2.1 The Euler-Poincaré Characteristic
The global topological health of a surface mesh is governed by the Euler-Poincaré relation:

$$\chi = V - E + F = 2(1 - g) - b$$

where $V$ is the vertex count, $E$ is the unique edge count, $F$ is the face count, $g$ is the genus (number of through-holes or handles), and $b$ is the number of open boundary loops. For a closed sphere-equivalent manifold ($g=0, b=0$), $\chi = 2$.

### 2.2 Boundary Loop Cycle Detection
Edges in the mesh are sorted and aggregated using hash-based grouping:

$$E_{\text{sorted}} = \left\{ (\min(u, v), \max(u, v)) \mid (u, v) \in E \right\}$$

Let $c(e)$ denote the incidence count of edge $e$.
- **Boundary Edges:** $\mathcal{E}_{\text{bound}} = \{ e \in E_{\text{sorted}} \mid c(e) = 1 \}$
- **Interior Manifold Edges:** $\mathcal{E}_{\text{manifold}} = \{ e \in E_{\text{sorted}} \mid c(e) = 2 \}$
- **Non-Manifold Edges:** $\mathcal{E}_{\text{non\_manifold}} = \{ e \in E_{\text{sorted}} \mid c(e) > 2 \}$

To identify independent topological holes, the boundary edge graph $G_{\text{bound}} = (V_{\text{bound}}, \mathcal{E}_{\text{bound}})$ is constructed. The fundamental cycles (holes) are extracted via cycle basis decomposition (`nx.cycle_basis(G_bound)`).

### 2.3 Controlled Hole Healing
To satisfy the persistent engineering constraint (*"Never force watertight geometry at the expense of accuracy"*), hole filling is strictly controlled by cycle length:
- If a cycle length $k \le 4$, it is triangulated directly:
  - $k = 3$: Append single face $(v_0, v_1, v_2)$.
  - $k = 4$: Append two faces $(v_0, v_1, v_2)$ and $(v_0, v_2, v_3)$.
- If $5 \le k \le \tau_{\text{hole}}$ (where $\tau_{\text{hole}} = 35$ vertices):
  - Compute boundary loop centroid: $c = \frac{1}{k} \sum_{i=0}^{k-1} v_i$.
  - Append $c$ to the vertex buffer and generate a triangle fan: $\{ (v_i, v_{i+1}, c) \mid i \in [0, k-1] \}$.
- If $k > \tau_{\text{hole}}$:
  - The opening is **preserved intact**. Large openings represent intentional physical apertures (e.g., hollow flashlight barrels, mug openings, chair leg spans) and must not be artificially closed with planar membranes.

---

## 3. Curvature-Aware Multi-LOD Decimation

To optimize asset runtime performance across platforms (desktop, web 3D, mobile AR/VR), Phase 01F generates a 5-tier Level of Detail (LOD) hierarchy:

| Level | Target Ratio | Target Polygon Budget | Use Case |
| :---: | :---: | :---: | :--- |
| **LOD0** | 1.00 (100%) | Master / Raw Resolution | Close-up hero renders, cinematic inspections. |
| **LOD1** | 0.75 (75%) | High Resolution | First-person interactive gameplay. |
| **LOD2** | 0.50 (50%) | Medium Resolution | Standard third-person distance view. |
| **LOD3** | 0.25 (25%) | Low Resolution | Mid-distance scene background objects. |
| **LOD4** | 0.10 (10%) | Proxy / Mobile | Far horizon or mobile low-power rendering. |

### 3.1 Quadric Error Metric (QEM) Simplification
Simplification executes edge contractions $(v_i, v_j) \to \bar{v}$ minimizing quadric surface error:

$$Q(v) = v^T \left( \sum_{p \in \text{planes}(v)} p p^T \right) v$$

Attribute retention (vertex colors and UV parameters) is guaranteed by projecting the decimated vertices back onto the master LOD0 mesh using a $k$-d tree nearest-neighbor query (`cKDTree.query`).

### 3.2 Geometric Fidelity Tracking
Each generated LOD level is audited by evaluating the one-sided Chamfer deviation against the unsimplified master geometry:

$$\mathcal{L}_{\text{Chamfer}}(\text{LOD}_k, \text{LOD}_0) = \frac{1}{|V_k|} \sum_{v \in V_k} \min_{u \in V_0} \|v - u\|_2$$

---

## 4. Hybrid Compatibility Rejection & Excessive Completion Gating

Phase 01F remedies two critical failure modes in hybrid reconstruction:

### 4.1 Incompatible Generative Prior Rejection
When an incompatible prior (e.g., chair image) is provided for a dissimilar photogrammetric mesh (e.g., flashlight), spatial alignment evaluates:
1. Normalized bounding aspect ratio vector distance:
   $$\mathbf{r}_{\text{target}} = \frac{\text{sort}(e_{\text{target}})}{\max(e_{\text{target}})}, \quad \mathbf{r}_{\text{prior}} = \frac{\text{sort}(e_{\text{prior}})}{\max(e_{\text{prior}})}$$
   $$\Delta_{\text{aspect}} = \| \mathbf{r}_{\text{target}} - \mathbf{r}_{\text{prior}} \|_2$$
2. Scale-normalized ICP residual error $\mathrm{RMSE} / \text{diag}(\mathcal{M}_{\text{target}})$.

A prior is **rejected** (`is_compatible = False`) if:

$$\left(\frac{\mathrm{RMSE}}{\text{diag}} > 0.40\right) \quad \text{or} \quad \left(\Delta_{\text{aspect}} > 0.30 \;\text{ and }\; \frac{\mathrm{RMSE}}{\text{diag}} > 0.10\right)$$

When rejected, the hybrid pipeline halts with `status = FAILED`, preventing geometric corruption of verified photogrammetry.

### 4.2 Excessive AI Geometry Completion Flagging
If the AI-estimated surface area exceeds 70% of the total mesh:
- The asset is tagged with `excessive_ai_completion_flagged = True`.
- Actionable guidance is emitted warning that the object is predominantly synthetic and recommending additional physical multi-view capture.

---

## 5. PBR Material Estimation & Seam Harmonization

The `PBREstimator` module synthesizes standard Physically Based Rendering texture maps:

1. **Albedo Map (`texture_albedo.png`):** Diffuse color reflectance atlas.
2. **Tangent-Space Normal Map (`texture_normal.png`):** Evaluated from image luminance gradients using Sobel operators:
   $$\nabla I = \left(\frac{\partial I}{\partial x}, \frac{\partial I}{\partial y}\right), \quad \mathbf{n} = \frac{(-\sigma \nabla I_x, -\sigma \nabla I_y, 1)}{\sqrt{\sigma^2 \|\nabla I\|^2 + 1}}$$
3. **Roughness Map (`texture_roughness.png`):** Specular highlight inversion modulating microfacet roughness ($R \in [0.08, 0.92]$).
4. **Metallic Map (`texture_metallic.png`):** Differentiates dielectric surfaces ($M \approx 0.05$) from conductive metals ($M \approx 0.85$) based on high-reflectance low-saturation specular highlights and semantic category hints.
5. **Ambient Occlusion Map (`texture_ao.png`):** Cavity shading estimated from normalized Laplacian curvature: $\mathrm{AO} = 1 - 0.35 \max(0, -\nabla^2 I)$.
6. **Provenance Texture Map (`texture_provenance.png`):** Explicit 2D color mask encoding physical evidence:
   - **Observed:** `#23CD23` (Green)
   - **Interpolated:** `#EBD723` (Yellow)
   - **AI Estimated:** `#00A0FF` (Cyan)

### 5.1 UV-Aware Seam Blending
To prevent visible step artifacts along boundaries where photographic textures meet AI completions, `harmonize_seam` applies a cosine-feathered transition across a 7-pixel boundary band:

$$\alpha(d) = \mathrm{clip}\left(\frac{\mathrm{dist}(x, y)}{W_{\text{blend}}}, 0, 1\right)$$

$$I_{\text{harmonized}} = \alpha \cdot I_{\text{original}} + (1 - \alpha) \cdot I_{\text{blurred}}$$
