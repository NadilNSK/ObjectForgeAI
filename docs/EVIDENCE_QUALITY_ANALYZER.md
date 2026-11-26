# ObjectForge AI — Evidence Quality Analyzer Specification
## Quantitative Validation Metrics, Algorithmic Detectors, and Photogrammetric Feasibility Gates

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Computer Vision & Quality Assurance Team  

---

## 1. Overview & Architectural Role

The **Evidence Quality Analyzer** is an automated gatekeeper. It audits incoming image files and video frames before expensive Structure-from-Motion (SfM) or neural radiance field computation begins.

By identifying motion blur, low overlap, exposure clipping, duplicate frames, and uncalibrated viewpoints upfront, the system avoids hours of wasted GPU compute and gives users instant, actionable feedback on how to improve their capture.

---

## 2. Quality Analysis Pipeline & Metrics

```mermaid
flowchart TD
    File["Incoming Evidence File (Image / Video)"] --> Dec["1. File Format & Integrity Decoder"]
    Dec -->|Format Valid| Geom["2. Dimension & Aspect Ratio Validator"]
    Geom --> Sharp["3. Laplacian Variance Sharpness & Blur Detector"]
    Sharp --> Exp["4. Histogram Luminance & Exposure Auditor"]
    Exp --> Dup["5. Perceptual Hash (pHash) Duplicate Filter"]
    Dup --> Feat["6. ORB / SIFT Feature Density Extractor"]
    Feat --> Overlap["7. Pairwise Feature Matching & Overlap Estimator"]
    Overlap --> Report["EvidenceQualityReport Contract Instance"]
```

### 2.1 File Validation & Integrity Decoder
- Validates magic bytes against claimed MIME types (JPEG: `\xFF\xD8\xFF`, PNG: `\x89\x50\x4E\x47`, MP4: `ftyp`).
- Rejects corrupted bitstreams, truncated files, and decompression bombs.

### 2.2 Sharpness & Motion Blur Detection
- **Metric:** Variance of the Laplacian operator:
  $$\text{Sharpness Score} = \text{Var}(\nabla^2 I) = \frac{1}{WH} \sum_{x,y} (L(x,y) - \bar{L})^2$$
  where $L = I * \begin{bmatrix} 0 & 1 & 0 \\ 1 & -4 & 1 \\ 0 & 1 & 0 \end{bmatrix}$.
- **Thresholds:**
  - $\text{Score} \ge 100.0$: Sharp, high-contrast details (PASS).
  - $50.0 \le \text{Score} < 100.0$: Marginal sharpness; soft edges (WARNING).
  - $\text{Score} < 50.0$: Severe motion or defocus blur (FAIL / REJECT).

### 2.3 Exposure & Dynamic Range Auditing
- **Metric:** Luminance histogram clipping percentage:
  $$\text{Under-Exposure} = \frac{\sum_{I < 10} 1}{WH}, \quad \text{Over-Exposure} = \frac{\sum_{I > 245} 1}{WH}$$
- **Thresholds:** If either metric exceeds 15% of foreground pixels, an exposure warning is flagged.

### 2.4 Duplicate & Near-Duplicate Filtering
- **Metric:** Perceptual Image Hashing (Difference Hash / pHash) and Euclidean distance on DINOv2 CLS tokens:
  $$\text{Hamming Distance}(H_A, H_B) \le 5 \implies \text{DUPLICATE}$$
- **Action:** Redundant burst shots that provide zero new camera parallax are flagged and skipped to reduce SfM compute overhead.

### 2.5 Pairwise Overlap & Feature Matching
- **Metric:** Ratio of mutual inlier feature matches using SIFT / ORB with RANSAC epipolar fundamental matrix filtering:
  $$\text{Overlap Score}(A, B) = \frac{2 \cdot N_{\text{inliers}}}{N_A + N_B}$$
- Pairs with overlap $< 0.20$ lack sufficient baseline connectivity for camera registration.

### 2.6 Viewpoint Coverage & Gap Detection
- Spherical Delaunay triangulation of estimated camera optical centers around the object centroid.
- Angular sectors with voronoi gaps $> 60^\circ$ are explicitly identified as missing coverage (e.g. `missing_viewpoint_angles: ["underside_table_view", "rear_left_oblique"]`).

---

## 3. Ground-Truth Rule on Quality Claims

The Evidence Quality Analyzer strictly adheres to the following engineering axioms:
1. **Never fabricate quality scores:** All sharpness, contrast, and overlap metrics must be the direct mathematical output of pixel operations.
2. **Never claim missing viewpoints without geometric triangulation:** Gaps in coverage are only reported when verified against camera pose matrices or verified component absence.
3. **Structured Outputs:** Results must be returned as typed [EvidenceQualityReport](file:///d:/My%20Projects/ObjectForgeAI/packages/contracts/models.py) instances with concrete remedies.
