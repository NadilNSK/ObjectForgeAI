# ObjectForge AI — Phase 01B Reconstruction Audit Report
## Root-Cause Investigation of Geometry Anomalies & Upstream Discrepancies

**Project:** ObjectForge AI — Intelligent Multimodal 3D Object Reconstruction and Asset Generation Platform  
**Document Type:** Technical Systems & Architectural Audit  
**Phase:** Phase 01B Remediation  
**Date:** 2026-11-26  
**Status:** AUDIT COMPLETED — ROOT CAUSE ISOLATED  

---

## 1. Executive Summary of Audit Findings

A rigorous line-by-line audit comparing the ObjectForge AI engine adapter (`engines/triposr_adapter.py`) against the official upstream TripoSR reference implementation (`tsr/system.py`, `tsr/models/isosurface.py`) was conducted.

The audit uncovered a **critical foundational defect**:
> **The pretrained weights checkpoint (`model.ckpt`, 1.67 GB) was never loaded by the adapter.**  
> The model architecture was instantiated with uninitialized PyTorch parameters (random weights). This compressed the output neural density field into near-zero values (`[0.18, 2.03]`), causing the standard TripoSR extraction threshold of `25.0` to fail completely. To bypass the Marching Cubes exception, an uncalibrated adaptive threshold `(min+max)/2` was introduced. At resolution 128, this adaptive threshold intersected random Gaussian noise to produce sparse 30–84 face fragments; at resolution 256, it triangulated the entire noise volume, generating an astronomical 17,554,730 faces!

---

## 2. Detailed Upstream vs. Adapter Comparison

| Component / Subsystem | Official Upstream TripoSR | Existing ObjectForge Adapter (`triposr_adapter.py`) | Finding / Impact |
| :--- | :--- | :--- | :--- |
| **Model Weights Loading** | `TSR.from_pretrained("stabilityai/TripoSR", "config.yaml", "model.ckpt")`<br>Downloads and loads 1.67 GB checkpoint into backbone and decoder. | `if self._weights_path and self._weights_path.exists(): model.load_state_dict(...) else: Initializing model architecture (base weights)...`<br>`_weights_path` was `None`. | **CRITICAL DEFECT:** Neural backbone executed with random initialization. Only DINO ViT feature extractor was loaded from HuggingFace. |
| **Density Activation & Range** | NeRF MLP density head output activated via `exp()` with bias `-1.0`. Real trained densities range from `0.0` (empty space) to `> 50.0` (solid surfaces). | Random weights produced untrained densities confined to `[0.05, 8.38]` or `[0.18, 2.03]`. | Real object surface boundary was never synthesized by the untrained NeRF MLP. |
| **Isosurface Extraction Threshold** | Fixed constant `threshold = 25.0`. Evaluated as `level = -(density - 25.0) = 0.0`. | Replaced with dynamic adaptive threshold: `threshold = (d_min + d_max) * 0.5`. | **ROOT CAUSE OF FACE EXPLOSION:** In a 3D volume of random Gaussian values, `(min+max)/2` cuts directly through the mean of the noise. At grid 256, it generates ~17.5M noise-surface triangles! |
| **Marching Cubes Helper** | Uses `torchmcubes.marching_cubes` or `mcubes.marching_cubes`. | Fallback chain to `skimage.measure.marching_cubes` added. | Functionally equivalent algorithmically, but `skimage` requires `level` to strictly lie within `[vol.min, vol.max]`. |
| **Grid Coordinates & Normalization** | Linspace `[0, 1]` scaled to `[-radius, radius]` where `radius = 0.87`. | Preserved correctly. | Coordinate transformation logic is mathematically sound. |
| **Background Removal & Preprocessing** | Uses `rembg` with foreground resizing to 0.85 ratio and neutral gray RGB compositing. | Custom fallback with OpenCV/NumPy alpha thresholding. | Works, but official `rembg` (u2net) provides superior soft-edge segmentation for non-transparent inputs. |
| **Python Environment Compatibility** | Requires Python 3.10 – 3.12. | Host environment was configured with experimental Python 3.14. | Python 3.14 lacks PyTorch CUDA wheels, forcing CPU execution. Python 3.12 is present on the host and fully supported. |

---

## 3. Mathematical Proof of Abnormal Geometry Root Cause

### The TripoSR NeRF Density Formulation:
In TripoSR, density $\sigma(x, y, z)$ is computed by passing 3D coordinates through a 9-layer MLP with cross-attention to the 3D triplane representation:
$$\sigma = \exp(\text{MLP}(\text{Triplane}(x, y, z)) - 1.0)$$

With properly trained weights:
- Empty space (background): $\text{MLP} \ll 0 \implies \sigma \to 0$
- Solid surface boundary: $\sigma \approx 25.0$
- Solid object interior: $\sigma \gg 50.0$

With random initialization (untrained weights):
- The MLP output is zero-mean Gaussian: $\mathcal{N}(0, \sigma^2)$
- $\sigma \approx \exp(-1.0 + \mathcal{N}(0, \sigma^2)) \in [0.1, 2.0]$
- Because $\sigma < 25.0$ everywhere in the volume, `density - 25.0 < 0` across all grid cells. No isosurface exists at `threshold = 25.0`.

### The Adaptive Threshold Failure Mode:
When the threshold was set adaptively to $\tau = \frac{\sigma_{\min} + \sigma_{\max}}{2}$:
- $\tau$ is forced to the exact midpoint of the random volume noise.
- Every voxel has an independent $\approx 50\%$ probability of being above or below $\tau$.
- In a grid of resolution $N \times N \times N$:
  - For $N = 128$: $128^3 = 2,097,152$ voxels. Due to spatial correlation in low-frequency random embeddings, only a few small boundary islands intersect the boundary $\implies$ 30–84 vertices.
  - For $N = 256$: $256^3 = 16,777,216$ voxels. The high-resolution sampling resolves high-frequency noise fluctuations, creating a sponge-like fractal isosurface across almost every cubic cell $\implies$ **17,554,730 faces**!

---

## 4. Remediation Action Plan

1. **Download Official Weights:** Download `model.ckpt` (1.67 GB) from `stabilityai/TripoSR` and cache it permanently in the project environment.
2. **Correct Adapter Weight Loading:** Update `engines/triposr_adapter.py` to automatically download/load `model.ckpt` via `hf_hub_download` or local cache.
3. **Restore Official Extraction Threshold:** Reset Marching Cubes threshold to official `25.0` (with configurable bounds).
4. **Transition to Python 3.12:** Establish a supported Python 3.12 environment with official PyTorch CUDA 12.1/12.4 support.
5. **Verify Reconstructions:** Re-run reconstructions with genuine weights, proving that face counts return to standard expected distributions (10k – 50k faces).
