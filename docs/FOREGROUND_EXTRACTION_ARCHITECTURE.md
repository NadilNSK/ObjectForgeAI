# ObjectForge AI — Foreground Extraction Architecture & Alpha Matting

**Subsystem**: Image Processing & Alpha Cutout Compositing  
**Date**: November 2026  

---

## 1. Foreground Extraction Pipeline

The foreground extraction pipeline generates clean, transparent imagery required for 3D reconstruction texturing, silhouette visual hull carving, and UI asset inspection.

```
                  [Raw Photographic Input (RGB)]
                                 │
                                 ▼
                     [Binary Silhouette Mask]
                                 │
       ┌─────────────────────────┴─────────────────────────┐
       │ (Optional Soft Feathering)                        │ (Direct Binary Cut)
       ▼                                                   ▼
 [Trimap Generator]                                 [Bitwise AND]
   - Definite Foreground (255)                             │
   - Definite Background (0)                               │
   - Unknown Band (128)                                    │
       │                                                   │
       ▼                                                   │
 [Guided Filter Refinement]                                │
   - Radius: 4px, Epsilon: 1e-4                            │
   - Image Guidance (RGB)                                  │
       │                                                   │
       ▼                                                   ▼
 [8-bit Soft Alpha Channel]                       [Binary Alpha Channel]
       │                                                   │
       └─────────────────────────┬─────────────────────────┘
                                 │
                                 ▼
                       [Compositing Engine]
       ┌─────────────────────────┼─────────────────────────┐
       ▼                         ▼                         ▼
[foreground_rgba.png]   [foreground_preview.png]  [foreground_contour.png]
  (4-channel BGRA)       (Neutral Gray #808080)     (Green #00FF00 Outer)
```

---

## 2. Guided Filter Boundary Feathering

To avoid pixelated "staircase" aliasing around curved surfaces, fuzzy knurling, hair, and transparent boundaries, ObjectForge AI implements a Guided Filter:

$$\alpha_i = \bar{a}_k I_i + \bar{b}_k$$

Where:
- $I_i$ is the RGB guidance pixel.
- $\bar{a}_k, \bar{b}_k$ are linear coefficients computed from the local window covariance:
$$a_k = \frac{\text{cov}_{I,p}}{\sigma_I^2 + \epsilon}$$
$$b_k = \bar{p}_k - a_k \bar{I}_k$$

This preserves sharp structural edges while feathering semi-transparent boundaries.

---

## 3. Asset Integrity Standards

1. **Dimensional Invariance**: The extracted RGBA cutout strictly preserves the width, height, and coordinate grid of the input image.
2. **Aspect Ratio Preservation**: No stretching, non-uniform scaling, or canvas cropping is introduced.
3. **EXIF & Color Profile**: ICC color profiles (sRGB) and orientation metadata are preserved across outputs.
