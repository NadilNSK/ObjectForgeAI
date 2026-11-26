# ObjectForge AI — 2D Object Recognition Implementation
## Multi-Tier Detection, Open-Vocabulary Grounding and Fallback Architecture

**Document Version:** 1.0.0  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Computer Vision Engineering  

---

### 1. Architectural Overview

The object recognition pipeline is centered around `UnifiedObjectDetector` (`engines/vision/detector.py`), which implements the formal contract `packages.contracts.interfaces.ObjectDetector`.

The detector coordinates three specialized adapters:
1. **`YoloDetectorAdapter` (`engines/vision/adapters/yolo_adapter.py`):** Fast-path standard detection using `yolov8n.pt`. Maps 80 standard COCO classes to canonical `ObjectCategory` enumerations.
2. **`YoloWorldAdapter` (`engines/vision/adapters/yolo_world_adapter.py`):** Open-vocabulary zero-shot promptable detector using `yolov8s-worldv2.pt`. Encodes arbitrary text queries into dynamic classifier heads via offline CLIP embeddings.
3. **`SaliencyProposalAdapter` (`engines/vision/adapters/saliency_adapter.py`):** Computer vision fallback extracting prominent foreground bounding boxes via Otsu binarization and morphological edge contour analysis.

---

### 2. Multi-Tier Detection Flowchart

```mermaid
flowchart TD
    Input["Input Image Frame (URI / Path)"] --> CheckPrompt{"User Text Query Provided?"}
    
    CheckPrompt -->|Yes| Prompted["YoloWorldAdapter (yolov8s-worldv2.pt)"]
    CheckPrompt -->|No| Standard["YoloDetectorAdapter (yolov8n.pt)"]
    
    Prompted --> EvaluateCount{"Detections Found?"}
    Standard --> EvaluateCount
    
    EvaluateCount -->|Yes (>=1)| NMSFilter["IoU Non-Maximum Suppression (0.85 Threshold)"]
    EvaluateCount -->|No (0 Detections)| Saliency["SaliencyProposalAdapter (Otsu + Canny Contours)"]
    
    Saliency --> LabelUnknown["Label as 'unidentified_physical_object' (Category: UNKNOWN)"]
    LabelUnknown --> NMSFilter
    
    NMSFilter --> TargetSelector["TargetSelector (Explicit ID / BBox / Reversible Suggestion)"]
    TargetSelector --> Output["ObjectDetection Contracts (Normalized ymin, xmin, ymax, xmax)"]
```

---

### 3. Coordinate Spaces & Bounding Box Normalization

The pipeline enforces dual coordinate representations:
- **Normalized Coordinates (`bounding_box_2d`):** $(y_{\min}, x_{\min}, y_{\max}, x_{\max})$ in $[0.0, 1.0]$. Invariant to image downsampling, responsive canvas display, and Three.js UV projection.
- **Pixel Coordinates (`pixel_bounding_box`):** $(y_{\min}, x_{\min}, y_{\max}, x_{\max})$ in integer pixels $[0, H] \times [0, W]$ for direct OpenCV/Pillow cropping.

#### Mathematical Normalization Invariant:
$$y_{\min} = \frac{Y_{\min,\text{px}}}{H}, \quad x_{\min} = \frac{X_{\min,\text{px}}}{W}, \quad y_{\max} = \frac{Y_{\max,\text{px}}}{H}, \quad x_{\max} = \frac{X_{\max,\text{px}}}{W}$$
$$\text{Subject to: } 0.0 \le y_{\min} < y_{\max} \le 1.0, \quad 0.0 \le x_{\min} < x_{\max} \le 1.0$$

---

### 4. Non-Maximum Suppression & Duplicate Filtering

When open-vocabulary queries contain overlapping semantic terms (e.g. `chair`, `seat`, `armchair`), the detector executes IoU NMS to eliminate duplicate candidate boxes:

$$\text{IoU}(A, B) = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}$$

If $\text{IoU}(A, B) > 0.85$ and the labels match, the candidate with the lower model confidence score is discarded.
