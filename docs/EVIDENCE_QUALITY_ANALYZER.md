# ObjectForge AI — Evidence Quality Analyzer Specification & Implementation
## Quantitative Validation Metrics, Algorithmic Detectors, and Photogrammetric Feasibility Gates

**Document Version:** 2.0.0  
**Phase:** Phase 01C.4 (Completed)  
**Date:** 2026-11-26  
**Module:** `engines/evidence/quality_analyzer.py`, `engines/evidence/ingestion.py`, `engines/evidence/multi_image.py`  

---

## 1. Overview & Architectural Role

The **Evidence Quality Analyzer** is an automated, real-time gatekeeper. It audits incoming image files, multi-view collections, and video frames before expensive Structure-from-Motion (SfM) bundle adjustment or neural reconstruction begins.

By identifying motion blur, low overlap, exposure clipping, duplicate frames, and uncalibrated viewpoints upfront, the system avoids hours of wasted GPU compute and gives users instant, actionable feedback on how to improve their capture.

---

## 2. Quality Analysis Pipeline & Metrics

```mermaid
flowchart TD
    File["Incoming Evidence (Directory / Images / Video)"] --> Dec["1. File Format & Integrity Decoder (EvidenceIngestor)"]
    Dec -->|Preserve Evidence| Geom["2. Dimension, EXIF & Video Metadata Validator"]
    Geom --> Sharp["3. Laplacian Variance Sharpness & Blur Detector"]
    Sharp --> Exp["4. Histogram Luminance & Shadow/Highlight Clipping Auditor"]
    Exp --> Dup["5. SHA-256 Exact & dHash Near-Duplicate Detector"]
    Dup --> Feat["6. SIFT / ORB Feature Extraction & Lowe's Matching"]
    Feat --> Ransac["7. RANSAC Fundamental Matrix Geometric Verification"]
    Ransac --> Graph["8. Covisibility Connectivity Graph & Cluster Analysis"]
    Graph --> Light["9. Multi-View Photometric Consistency Audit"]
    Light --> Readiness["10. Reconstruction Readiness Assessor & Mode Resolution"]
    Readiness --> Report["UnifiedEvidenceReport Contract & Visual Graph Plot"]
```

### 2.1 File Ingestion & Integrity Validation (`EvidenceIngestor`)
- Validates file formats: JPEG, PNG, WebP, TIFF, BMP, MP4, MOV, AVI, MKV.
- Safe decode using both PIL (`img.verify()`) and OpenCV (`cv2.imread()`).
- Video stream inspection via OpenCV `cv2.VideoCapture` (FPS, frame count, duration, resolution, codec, and keyframe sample extraction).
- Strict preservation of raw evidence without mutating, moving, or resizing original files on disk.
- Resource limits enforced: Max 200 MB per file, min resolution $32 \times 32\text{px}$, max resolution $16384 \times 16384\text{px}$.

### 2.2 Sharpness & Motion Blur Detection (`EvidenceQualityAnalyzer`)
- **Metric:** Variance of the Laplacian operator:
  $$\text{LapVar} = \text{var}(\nabla^2 I_{gray})$$
- **Normalized Score:**
  $$\text{Sharpness Score} = \min\left(1.0, \frac{\sqrt{\text{LapVar}}}{25.0}\right)$$
- **Thresholds:**
  - $\text{LapVar} \ge 80.0$: Sharp, high-frequency details (`has_motion_blur = False`).
  - $\text{LapVar} < 80.0$: Motion or defocus blur detected (`has_motion_blur = True`).

### 2.3 Exposure & Clipping Auditing
- **Shadow Clipping Ratio:** Fraction of pixels with luminance $Y < 5$.
- **Highlight Clipping Ratio:** Fraction of pixels with luminance $Y > 250$.
- **RMS Contrast:** $\sigma(Y) / 255.0$.
- **Defects Flagged:**
  - Underexposure: mean luminance $< 0.20$ or shadow clipping $> 0.15$.
  - Overexposure: mean luminance $> 0.85$ or highlight clipping $> 0.15$.

### 2.4 Reconstruction Feasibility Formulation
$$\text{Feasibility} = 0.35 \times S_{\text{sharp}} + 0.25 \times S_{\text{exp}} + 0.20 \times S_{\text{contrast}} + 0.20 \times S_{\text{occ}}$$
- Score penalized if motion blur is present ($\times 0.5$ for severe blur) or clipping is excessive ($\times 0.6$).
- Categorized into `QualityRating`:
  - $\ge 0.80$: `EXCELLENT`
  - $\ge 0.60$: `GOOD`
  - $\ge 0.30$: `ACCEPTABLE`
  - $< 0.30$: `INSUFFICIENT_EVIDENCE`

---

## 3. Multi-Image Relationships & Covisibility Graph (`MultiImageAnalyzer`)

### 3.1 Duplicate Detection
- **Exact Duplicates:** SHA-256 byte hashing of file streams; identical hashes are grouped.
- **Near Duplicates:** 64-bit difference hash (dHash) computed on $9 \times 8$ grayscale downsamples. Pairs with Hamming distance $\le 4$ are flagged as near-duplicates with fractional similarity.

### 3.2 Keypoint Matching & RANSAC Geometric Verification
- Real feature extraction using OpenCV SIFT ($1000$ features) with fallback to ORB.
- Descriptor matching with `cv2.BFMatcher` and Lowe's ratio test ($0.75$).
- Epipolar geometric verification via RANSAC Fundamental Matrix:
  $$\mathbf{x}_2^T \mathbf{F} \mathbf{x}_1 = 0 \quad (\text{reprojection error} \le 3.0\text{px}, \text{confidence} = 0.99)$$
- Pairwise edge connection condition:
  $$\text{inlier\_matches\_count} \ge 15 \quad \text{and} \quad \text{inlier\_ratio} \ge 0.20$$

### 3.3 Graph Topology & Cluster Analysis
- **Nodes ($V$):** Valid evidence images.
- **Edges ($E$):** Geometrically verified pairwise connections.
- **Covisibility Density:** $D = \frac{2 \cdot |E|}{|V|(|V| - 1)}$.
- **Clustering:** Discovers connected components via BFS traversal. Detects isolated (orphaned) images and disjoint clusters (e.g. front-side vs back-side sets).
- **Visualization:** Deterministic circular layout plot rendered to `connectivity_graph.png` with cluster color coding, edge weighting, and diagnostics summary box.

---

## 4. Contract Conformance
- Fully conforms to data contracts defined in `packages/contracts/models.py`:
  - `EvidenceIngestionItemReport`, `EvidenceIngestionReport`
  - `EvidenceQualityReport`
  - `PairwiseMatch`, `ConnectivityCluster`, `ConnectivityGraphReport`
  - `LightingConsistencyReport`, `MultiImageAnalysisReport`
  - `ReconstructionReadinessReport`, `UnifiedEvidenceReport`
- Implements abstract interface `packages.contracts.interfaces.EvidenceAnalyzer`.
