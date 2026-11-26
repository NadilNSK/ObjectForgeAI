# ObjectForge AI — Semantic Object Understanding Implementation
## Photometric Extraction, Geometric Heuristics and Provenance Tracking

**Document Version:** 1.0.0  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Computer Vision & Architecture Team  

---

### 1. Architectural Mission

The `SemanticUnderstandingEngine` (`engines/vision/understanding.py`) implements the formal contract `packages.contracts.interfaces.ObjectUnderstandingEngine`.

Its mission is to elevate raw 2D bounding boxes into actionable 3D reconstruction knowledge:
- What is the physical object's structural symmetry?
- What are its visible sub-components?
- What is its dominant color palette and surface finish?
- Does it feature self-occluding concavities or delicate thin structures?
- What photogrammetric challenges will it present to multi-view feature matching?

---

### 2. Deep Semantic Understanding Pipeline

```mermaid
flowchart TD
    TargetBox["Confirmed Target Object Detection"] --> Crop["Bounding Box Crop Extraction"]
    
    Crop --> ColorAnalysis["K-Means Color Clustering (k=3 Dominant RGB & Hex)"]
    Crop --> Photometric["Luminance, Saturation & Highlight Clipping Analysis"]
    Crop --> EdgeAnalysis["Sobel Edge Density Gradient Response"]
    
    TargetBox --> CompQuery["ComponentAnalyzer (Prompted Open-Vocabulary Decomposition)"]
    
    ColorAnalysis --> SynthEngine["SemanticUnderstandingEngine"]
    Photometric --> SynthEngine
    EdgeAnalysis --> SynthEngine
    CompQuery --> SynthEngine
    
    SynthEngine --> Symmetry["Symmetry Estimation (Cylindrical / Bilateral / Spherical / Unknown)"]
    SynthEngine --> Materials["Material Estimation (Albedo, Roughness, Metallic Priors + Caveats)"]
    SynthEngine --> Complexity["Geometric Complexity Score (0.0 to 1.0)"]
    SynthEngine --> Challenges["Concavity & Thin Structure Detection"]
    
    Symmetry --> FinalAnalysis["ObjectAnalysis Domain Contract (Version 1.0.0)"]
    Materials --> FinalAnalysis
    Complexity --> FinalAnalysis
    Challenges --> FinalAnalysis
```

---

### 3. Quantitative Characteristic Extraction

#### 3.1 Dominant Color Clustering via K-Means
Within the target bounding box, RGB pixels are flattened into an $N \times 3$ matrix and clustered into $k=3$ centroids using Lloyd's algorithm:
$$\min_{\mu_1, \dots, \mu_k} \sum_{i=1}^N \min_{j \in \{1,\dots,k\}} \| x_i - \mu_j \|^2$$
Centroids are sorted by cluster frequency and exported as both integer tuples $(R, G, B)$ and hex strings `"#RRGGBB"`.

#### 3.2 Highlight Clipping Ratio
Specular reflections on metallic or glazed surfaces confound multi-view photogrammetry because pixel values vary with camera angle rather than adhering to Lambertian constancy. The highlight ratio is defined as:
$$\text{Highlight Ratio} = \frac{1}{W \times H} \sum_{x, y} \mathbb{I}(V(x, y) \ge 0.95)$$
Where $V(x, y)$ is the normalized HSV value channel.

#### 3.3 Apparent Edge Density
Surface texture complexity is measured by the proportion of high-gradient Sobel response pixels:
$$\text{Edge Density} = \frac{1}{W \times H} \sum_{x, y} \mathbb{I}\left(\sqrt{G_x^2 + G_y^2} > \tau_{\text{edge}}\right)$$

---

### 4. Geometric Complexity Scoring

The continuous complexity score $C \in [0.1, 0.95]$ is formulated as:
$$C = 0.20 + \min(0.50, 2.0 \cdot \text{EdgeDensity}) + \min(0.30, 0.08 \cdot N_{\text{comp}}) + \min(0.20, 0.05 \cdot \max(\text{AR}, \text{AR}^{-1}))$$
- Simple planar objects (tables, cubes) score $0.2 - 0.4$.
- Medium structured objects (chairs, shoes) score $0.5 - 0.7$.
- Highly detailed or articulated assemblies (gears, flashlights, filigree) score $0.7 - 0.95$.

---

### 5. Truth-in-Dimensioning & Optical Disclaimers

Every `ObjectAnalysis` instance enforces strict truth-in-engineering standards:
1. **No Fabricated 3D Volume:** The system never claims to measure physical 3D depths or millimeter extents from a single 2D photograph.
2. **No Physical PBR Certainty:** Roughness ($0.0 - 1.0$) and metallic ($0.0 - 1.0$) values are explicitly tagged as `HEURISTIC_ESTIMATE` nominal priors, accompanied by optical caveats.
3. **Explicit Provenance Attribution:** Every attribute maintains an audited `source_type` (`directly_observed`, `model_estimated`, `heuristic_estimate`, `user_provided`, `unknown`).
