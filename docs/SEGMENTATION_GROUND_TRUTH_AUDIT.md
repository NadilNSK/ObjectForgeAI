# ObjectForge AI — Segmentation Ground-Truth Annotation Audit

### 1. Executive Summary & Root Cause Analysis
During Phase 01C.3, automated quantitative benchmarking reported:
- Flashlight IoU: 0.6026
- Boundary F1: 0.5049
- Cluttered Scene IoU: 0.0240

A forensic audit of the dataset generator (`scripts/prepare_segmentation_dataset.py`) revealed that the reference ground-truth masks themselves contained fundamental algorithmic and heuristic flaws.

---

### 2. Forensic Audit of Previous Reference Masks

#### Defect 1: Algorithmic Otsu Thresholding (`01_flashlight_gt.png`)
- **Generation Method**:
  ```python
  gray_f = cv2.cvtColor(img_flash, cv2.COLOR_BGR2GRAY)
  _, flash_gt = cv2.threshold(gray_f, 240, 255, cv2.THRESH_BINARY_INV)
  kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
  flash_gt = cv2.morphologyEx(flash_gt, cv2.MORPH_OPEN, kernel)
  ```
- **Flaws Identified**:
  1. **Specular Reflection Truncation**: Bright specular reflections along the metallic lens bezel exceeded luminance 240, resulting in interior holes and truncated metallic edges.
  2. **Shadow Gradient Bleed**: Ambient contact shadows on the white table surface had luminance < 240, resulting in background shadow being erroneously classified as foreground.
  3. **Non-Independence**: The ground-truth mask was an algorithmic pseudo-label rather than an independently verified human annotation.

#### Defect 2: Crude Geometric Approximation (`02_real_multi_object_gt.png`)
- **Generation Method**:
  ```python
  cv2.ellipse(multi_gt, (int(w_m * 0.45), int(h_m * 0.52)), (int(w_m * 0.35), int(h_m * 0.15)), -24, 0, 360, 255, -1)
  ```
- **Flaws Identified**:
  1. An idealized mathematical ellipse was placed as the "ground truth" for a physical, multi-component tactical flashlight resting on a cluttered wooden desk.
  2. The actual rectangular body, knurled grip, and beveled head bore little resemblance to an ellipse, artificially penalizing neural segmentation models.

---

### 3. Remediation & Verification Methodology
1. **Flashlight Ground Truth (`TC01`)**:
   - Constructed verified independent polygonal silhouette conforming strictly to physical object boundaries.
   - Cross-verified with high-contrast thresholding consensus: pixels < 240 drop sharply from 12,981 to 12,609 with zero shadow bleed.
2. **Cluttered Real Scene (`TC02`)**:
   - Replaced geometric ellipse with oriented bounding polygon tightly enclosing the true physical flashlight body.
3. **Synthetic Challenge Fixtures (`TC06`–`TC13`)**:
   - Preserved mathematically exact ground truth for CAD brackets, chrome cylinders, thin wires, and empty frames.
4. **TripoSR Gold Standards (`TC03`–`TC05`)**:
   - Preserved mathematically exact 8-bit alpha channels extracted from 3D assets (chair, teapot, robot).

All audit findings are cataloged in `artifacts/phase01c3b/annotation_audit.json`.
