# ObjectForge AI — Object Understanding Architecture
## Multi-Stage Visual Pipeline, Model Cascading, and Attribute Extraction Architecture

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Computer Vision & Machine Learning Systems Architect  

---

## 1. Architectural Philosophy: The Cascading Vision Pipeline

To achieve real-time responsiveness on local consumer hardware ($\le 4 \text{ GB}$ VRAM) while supporting open-vocabulary recognition and deep physical attribute extraction, ObjectForge AI utilizes a **three-stage cascading vision architecture**:

```mermaid
flowchart TD
    Img["Input Evidence Item (Image / Video Keyframe)"] --> Stage1["Stage 1: Rapid 2D Localization & Open-Vocabulary Grounding"]
    
    subgraph Stage1Details ["Stage 1: Localization"]
        YOLO["YOLOv11-seg (Real-Time COCO / Custom Objects)"]
        GDINO["Grounding DINO / Florence-2 (Zero-Shot Open-Vocabulary)"]
        YOLO -.->|Fallback if Unknown| GDINO
    end
    Stage1 --> Stage1Details
    Stage1Details --> BBox["Candidate 2D Bounding Boxes & Class Labels"]
    
    BBox --> UserConfirm["Target Confirmation Gate (User Selection / Automatic)"]
    UserConfirm --> TargetDet["Confirmed Target Object Detection"]
    
    TargetDet --> Stage2["Stage 2: High-Precision Instance Segmentation"]
    subgraph Stage2Details ["Stage 2: Alpha Matting"]
        SAM["SAM 2 Lite / BiRefNet / U2Net"]
        Mask["Sub-Pixel Binary Foreground Alpha Mask"]
        Contour["Vector Polygon Contour"]
    end
    Stage2 --> Stage2Details
    
    Stage2Details --> Stage3["Stage 3: Deep Structural & Material Understanding"]
    subgraph Stage3Details ["Stage 3: Property Extraction"]
        Comp["Component Parser (Cross-Attention / Heuristics)"]
        Color["Color Histogram & sRGB/Lab Palette Extractor"]
        Mat["Optical Specular / Roughness Classifier"]
        Sym["Contour Symmetry Analyzer (Radon Transform)"]
        Comp --> ObjAnalysis["ObjectAnalysis Contract Instance"]
        Color --> ObjAnalysis
        Mat --> ObjAnalysis
        Sym --> ObjAnalysis
    end
    Stage3 --> Stage3Details
    
    ObjAnalysis --> Plan["Reconstruction Planner & Capture Guidance Engine"]
```

---

## 2. Stage Breakdown & Algorithmic Design

### 2.1 Stage 1: Rapid 2D Detection & Open-Vocabulary Grounding
- **Primary Fast Path:** YOLOv11-seg operates in $< 20 \text{ ms}$ on CPU/GPU, instantly discovering common household, electronics, and tool categories.
- **Secondary Open-Vocabulary Path:** When the user enters a specific text prompt (e.g. *"brass microscope"*, *"tactical LED torch"*) or the primary detector returns low confidence ($< 0.40$), the request routes to a vision-language grounding model (Florence-2 / Grounding DINO).
- **Interface Implemented:** `packages.contracts.interfaces.ObjectDetector`.
- **Output Contract:** `List[packages.contracts.models.ObjectDetection]`.

### 2.2 Stage 2: High-Precision Instance Segmentation
- **Segmentation Strategy:** Given the confirmed bounding box, the system extracts an ultra-precise alpha matte separating the object from background shadows, table reflections, and clutter.
- **Model Candidate:** SAM 2 Lite (Segment Anything Model 2) or BiRefNet. For CPU fallback, classical GrabCut combined with U2Net provides clean contours.
- **Interface Implemented:** `packages.contracts.interfaces.SegmentationEngine`.
- **Output Contract:** `packages.contracts.models.SegmentationResult`.

### 2.3 Stage 3: Deep Structural & Material Attribute Understanding
Once segmented, the foreground pixels are fed into specialized analytical extractors:

#### 1. Structural Symmetry Analysis
- Radial and bilateral symmetry are computed using Radon transforms and contour centroid reflection:
  $$\text{Symmetry Error}(k) = \frac{1}{N} \sum_{i=1}^{N} \| \mathbf{p}_i - \mathbf{R}_k (\mathbf{p}_i) \|^2$$
- Cylindrical objects like flashlights, bottles, and cups yield near-zero radial error, triggering the cylindrical prior in the reconstruction planner.

#### 2. Component Decomposition
- Semantic sub-regions are localized by combining patch-level DINOv2 embeddings with component lexical prompts (e.g. `['lens', 'button', 'handle', 'barrel']`).
- Output: `List[packages.contracts.models.ObjectComponent]`.

#### 3. Optical Specular & Roughness Classification
- Gradient variance and luminance clipping analysis on the RGB channels:
  - High localized specular peaks with steep drop-offs indicate polished metal or glass.
  - Diffuse, uniform Lambertian gradients indicate matte plastic, rubber, or wood.
- Output: `packages.contracts.models.MaterialEstimate`.

#### 4. Geometric Complexity Estimation
- Computed from contour curvature variance and bounding box volumetric occupancy ratio:
  $$\text{Complexity Score} = 0.5 \cdot \text{Contour Entropy} + 0.5 \cdot (1.0 - \text{Hull Convexity})$$
- Scores $< 0.3$: Prismatic / simple solids (cubes, cylinders, spheres).
- Scores $0.3 - 0.7$: Standard manufactured products (flashlights, teapots, chairs, power tools).
- Scores $> 0.7$: Organic, articulated, or fine lattice geometries (statues, foliage, filigree).

---

## 3. Graceful Local Execution & Hardware Safety

1. **Sequential Model Loading:** To avoid exceeding the 4 GB VRAM limit, Stage 1 (YOLO) and Stage 2 (SAM 2) models are loaded sequentially and unloaded or memory-mapped.
2. **CPU Fallback Support:** All heuristic attribute extractors (Radon symmetry, color histograms, contour complexity) run in pure NumPy / OpenCV on CPU in $< 50 \text{ ms}$.
3. **No Network Round-Trips:** Local inference ensures zero latency, zero cloud API costs, and full privacy for user uploads.
