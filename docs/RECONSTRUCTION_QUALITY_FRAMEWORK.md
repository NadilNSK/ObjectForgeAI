# ObjectForge AI — Reconstruction Quality Evaluation Framework
## Quantitative Metric Formulations, Ground-Truth Benchmarks, and Multi-Modal Acceptance Criteria

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Computer Vision Quality Assurance & Graphics Engineering Team  

---

## 1. Overview & Objective

To prevent false claims of reconstruction quality, ObjectForge AI decouples raw file serialization from **true physical fidelity**. A generated `.glb` file that loads without error is not necessarily an accurate representation of the physical object.

This framework defines mathematical, reproducible evaluation methods across geometric accuracy, optical consistency, camera registration, and runtime computational efficiency.

---

## 2. Quantitative Metric Formulations

### 2.1 Camera Registration & Reprojection Accuracy
- **Camera Registration Ratio:**
  $$R_{\text{reg}} = \frac{N_{\text{registered}}}{N_{\text{total}}}$$
  Measures the fraction of input photographs successfully localized in 3D Euclidean space by Structure-from-Motion.
- **Mean Reprojection Error (MRE):**
  $$\text{MRE} = \frac{1}{M} \sum_{i=1}^{M} \| \mathbf{x}_i - \pi(\mathbf{K}, \mathbf{R}, \mathbf{t}, \mathbf{X}_i) \|_2$$
  Evaluated in pixels over all 2D inlier feature tracks $\mathbf{x}_i$ against the 3D triangulated point $\mathbf{X}_i$ projected via camera matrix $\mathbf{K}[\mathbf{R} \mid \mathbf{t}]$.

### 2.2 Silhouette Consistency & Overlap
- **Silhouette IoU (Intersection-over-Union):**
  $$\text{IoU} = \frac{|\mathcal{S}_{\text{render}} \cap \mathcal{S}_{\text{mask}}|}{|\mathcal{S}_{\text{render}} \cup \mathcal{S}_{\text{mask}}|}$$
  where $\mathcal{S}_{\text{mask}}$ is the segmented ground-truth foreground mask from the reference image, and $\mathcal{S}_{\text{render}}$ is the 2D projected silhouette rendered from the reconstructed 3D mesh at the estimated camera pose.
- **Silhouette Precision:** $\frac{|\mathcal{S}_{\text{render}} \cap \mathcal{S}_{\text{mask}}|}{|\mathcal{S}_{\text{render}}|}$ (measures phantom volume; penalizes geometry that protrudes outside the object boundary).
- **Silhouette Recall:** $\frac{|\mathcal{S}_{\text{render}} \cap \mathcal{S}_{\text{mask}}|}{|\mathcal{S}_{\text{mask}}|}$ (measures surface completeness; penalizes missing parts).

### 2.3 Held-Out View Photometric Consistency
- **Methodology:** When $\ge 10$ multi-view images are provided, 10% of images are held out from the reconstruction pipeline. The reconstructed textured mesh is rendered from the exact pose of the held-out cameras.
- **Metrics Computed:**
  - **PSNR (Peak Signal-to-Noise Ratio):** $10 \log_{10} \left( \frac{\text{MAX}^2}{\text{MSE}} \right)$
  - **SSIM (Structural Similarity Index):** Measuring high-frequency structural preservation.
  - **LPIPS (Learned Perceptual Image Patch Similarity):** Deep feature distance measuring visual realism.

### 2.4 Geometric Accuracy vs. Ground-Truth (When Available)
When reference CAD geometry or LiDAR ground-truth is available (e.g. evaluating benchmark test suites):
- **Chamfer Distance ($d_{CD}$):**
  $$d_{CD}(\mathcal{S}_1, \mathcal{S}_2) = \frac{1}{|\mathcal{S}_1|} \sum_{x \in \mathcal{S}_1} \min_{y \in \mathcal{S}_2} \| x - y \|_2 + \frac{1}{|\mathcal{S}_2|} \sum_{y \in \mathcal{S}_2} \min_{x \in \mathcal{S}_1} \| y - x \|_2$$
- **Precision, Recall, and F-Score at Distance Threshold $\tau$:**
  $$\text{Precision}(\tau) = \frac{1}{|\mathcal{S}_1|} \sum_{x \in \mathcal{S}_1} \mathbb{I}\left( \min_{y \in \mathcal{S}_2} \|x - y\| < \tau \right)$$
  $$\text{Recall}(\tau) = \frac{1}{|\mathcal{S}_2|} \sum_{y \in \mathcal{S}_2} \mathbb{I}\left( \min_{x \in \mathcal{S}_1} \|y - x\| < \tau \right)$$
  $$F_1(\tau) = 2 \cdot \frac{\text{Precision}(\tau) \cdot \text{Recall}(\tau)}{\text{Precision}(\tau) + \text{Recall}(\tau)}$$

### 2.5 Topological Mesh Validity & Health
- **Watertightness Check:** Asserts that every edge in the mesh connects to exactly two faces (2-manifold solid) with 0 boundary edges.
- **Euler Characteristic Invariant:** $\chi = V - E + F = 2(1 - g)$ where $g$ is the genus.
- **Degenerate & Zero-Area Faces:** Count of triangles where colinearity produces zero area.
- **Main Connected Component Ratio:** Fraction of total faces belonging to the primary contiguous component; detects disconnected floating noise.

### 2.6 System & Computational Efficiency
- **Total Pipeline Duration ($T_{\text{total}}$):** Wall-clock time in seconds from ingestion to asset serialization.
- **Peak RAM ($M_{\text{RAM}}$):** Maximum resident set size (RSS) in megabytes.
- **Peak VRAM ($M_{\text{VRAM}}$):** Maximum GPU memory allocated in megabytes.

---

## 3. Categorized Quality Tier Ratings

Every reconstructed asset is evaluated by `packages.contracts.interfaces.QualityValidator` and assigned a standardized rating:

| Quality Tier | Criteria / Invariants | Action & User Visibility |
| :--- | :--- | :--- |
| **`EXCELLENT`** | Silhouette IoU $\ge 0.85$, Main component ratio $\ge 0.98$, Watertight, 0 degenerate faces | Model approved for production 3D asset library |
| **`GOOD`** | Silhouette IoU $\ge 0.75$, Main component ratio $\ge 0.90$, Manifold topology | Model approved with minor decimation recommendations |
| **`ACCEPTABLE`** | Silhouette IoU $\ge 0.65$, Main component ratio $\ge 0.80$, Valid geometry | Usable as rapid preview; prompts user for more evidence |
| **`DEFECTIVE_UNDERDENSE`**| Vertex count $< 1,000$ or Silhouette Recall $< 0.40$ (missing parts) | Flagged as defective; triggers capture guidance |
| **`DEFECTIVE_OVERDENSE`** | Face count $> 2,000,000$ without justification or Main component ratio $< 0.50$ | Flagged as defective noise; prompts re-processing |
| **`INSUFFICIENT_EVIDENCE`**| Camera registration failed or $< 3$ views matched | Job halted before mesh extraction; detailed guidance shown |

*Ground-Truth Guarantee:* Quality scores and tier ratings are strictly computed from measurable data. No numerical scores are ever fabricated.
