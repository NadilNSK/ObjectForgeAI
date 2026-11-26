# Intelligent Video-to-3D Reconstruction Reference

**ObjectForge AI — Core Photogrammetric and Video Engineering Specification**  
**Module:** `engines.video`  

---

## 1. Overview

Video streams present continuous spatial and temporal data. However, using raw video frames directly in Structure-from-Motion (SfM) causes severe computational bottlenecks ($O(N^2)$ matching over thousands of frames) and numerical instabilities due to zero-baseline camera motions and motion blur.

This reference outlines the mathematics of video keyframe extraction, blur filtering, baseline parallax estimation, and temporal target tracking.

---

## 2. Mathematical Formulations

### 2.1 Motion Blur Detection (Modified Laplacian Variance)
Given grayscale video frame $I_t(x, y)$, the Laplacian operator measures high-frequency edge transitions:
$$\nabla^2 I_t = \frac{\partial^2 I_t}{\partial x^2} + \frac{\partial^2 I_t}{\partial y^2}$$
The blur metric is the statistical variance of the discrete Laplacian convolution:
$$\mu_L = \frac{1}{W \cdot H} \sum_{x, y} (\nabla^2 I_t)(x, y)$$
$$\text{Sharpness}(I_t) = \sigma^2(\nabla^2 I_t) = \frac{1}{W \cdot H} \sum_{x, y} \left( (\nabla^2 I_t)(x, y) - \mu_L \right)^2$$
Frames with $\text{Sharpness}(I_t) < \tau_{sharp}$ (typically $80.0–150.0$ depending on sensor resolution) are discarded as motion-blurred.

### 2.2 Exposure Quality Metric
To prevent unmatchable washed-out or underexposed keyframes:
$$\bar{L}_t = \frac{1}{W \cdot H} \sum_{x, y} I_t(x, y)$$
$$\text{Clip}_{low} = \frac{1}{W \cdot H} \sum_{x, y} \mathbb{I}(I_t(x, y) < 5), \quad \text{Clip}_{high} = \frac{1}{W \cdot H} \sum_{x, y} \mathbb{I}(I_t(x, y) > 250)$$
A frame is valid if $30.0 \le \bar{L}_t \le 225.0$ and $\text{Clip}_{low} + \text{Clip}_{high} < 0.25$.

### 2.3 Temporal Baseline Parallax & Redundancy Filtering
Let $K_{last}$ be the most recently accepted keyframe, and $I_t$ be a candidate frame.
1. **Perceptual Distance (dHash):**
   Difference hash generates a 64-bit fingerprint:
   $$H(I) = \text{sign}(I(x+1, y) - I(x, y))$$
   $$\text{HammingDistance}(H(K_{last}), H(I_t)) \ge \delta_{hash}$$
   If Hamming distance is too small ($\le 4$), $I_t$ is rejected as redundant.
2. **Feature Displacement & Covisibility:**
   Fast keypoints $\{p_i\}$ and descriptors are extracted using ORB/SIFT.
   Matching $\{p_i\}$ in $K_{last}$ to $\{q_j\}$ in $I_t$ yields matched correspondence pairs $\{ (p_k, q_k) \}_{k=1}^P$.
   - **Covisibility Constraint:** $P \ge P_{min} \approx 40$ matches to guarantee track continuity.
   - **Baseline Parallax Constraint:** The average keypoint displacement vector:
     $$\bar{d} = \frac{1}{P} \sum_{k=1}^P \| q_k - p_k \|$$
     If $\bar{d} < d_{min} \approx 15\text{ pixels}$, the camera is stationary or rotating in-place with near-zero baseline. The frame is skipped.
     If $\bar{d} > d_{max} \approx 250\text{ pixels}$ or $P < P_{min}$, the camera has moved too far; intermediate frames must be examined to avoid track loss.

### 2.4 Lucas-Kanade Temporal Target Tracking
Given target object bounding box $B_0 = [x_0, y_0, w_0, h_0]$ on keyframe $0$:
1. Salient Shi-Tomasi corners are detected inside $B_t$:
   $$\lambda_{min}(J^T J) > \tau_{corner}$$
2. Points are tracked into frame $t+1$ via pyramidal Lucas-Kanade:
   $$I_t(x, y) \approx I_{t+1}(x + u, y + v)$$
3. **Forward-Backward Consistency:**
   Points are tracked forward to $t+1$, then backward to $t$. If $\| p_{forward-backward} - p \| > 1.5\text{ px}$, the point is pruned.
4. Bounding box $B_{t+1}$ is updated from the median shift and bounding envelope of surviving inlier points.
5. **Anomaly Detection:**
   - Inlier count $< 8 \implies$ Tracking lost / severe occlusion.
   - Scale change factor outside $[0.6, 1.8] \implies$ Scale drift error.
   - Box exits frame boundaries $\implies$ Out-of-view error.

---

## 3. Mixed Modality Ingestion

When mixed video streams and still photographs are provided:
1. Videos are processed first to extract high-parallax, non-redundant keyframes $\{K_v\}$.
2. High-resolution photographs $\{P_s\}$ are ingested and quality-checked via `EvidenceQualityAnalyzer`.
3. An exact and near-duplicate audit ensures no overlap between extracted keyframes and still photos.
4. Unified image collections with standardized provenance tagging (`is_video_keyframe=True/False`) are dispatched to the photogrammetry pipeline.
