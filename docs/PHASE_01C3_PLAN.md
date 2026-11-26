# ObjectForge AI — Phase 01C.3 Implementation Plan
## Intelligent Object Segmentation, Foreground Extraction and Interactive Target Selection Engine

**Status**: Completed  
**Author**: Senior Computer Vision & AI Architecture Team  
**Date**: November 2026  
**Scope**: Phase 01C.3 Architectural Specification  

---

## 1. Architectural Mission

Phase 01C.3 establishes high-fidelity object isolation for ObjectForge AI. The subsystem transforms 2D bounding box proposals and user interactive prompts into pixel-accurate foreground binary masks, soft alpha mattes, and clean RGBA cutouts. This foreground evidence directly drives downstream multi-view photogrammetry, visual hull reconstruction, NeRF/Gaussian splat filtering, and texture projection without background artifact contamination.

```
                              [Visual Evidence Frame]
                                         │
                                         ▼
                     [Prompt Manager (Box / Point Prompts)]
                                         │
                                         ▼
     ┌───────────────────────────────────────────────────────────────────────┐
     │                     Segmentation Model Adapter                        │
     │   FastSAM-s (Neural Prior)  ◄───►  Classical GrabCut (Deterministic)  │
     └───────────────────────────────────┬───────────────────────────────────┘
                                         │ Multimask Candidates
                                         ▼
                     [Component Preserver (Thin Safeguards)]
                                         │
                                         ▼
                       [Mask Validator (IoU, Dice, BF1)]
                                         │
                                         ▼
                     [Alpha Matting Engine (Guided Filter)]
                                         │
                                         ▼
       ┌─────────────────────────────────┴─────────────────────────────────┐
       ▼                                 ▼                                 ▼
[RGBA Cutout PNG]               [Contour Overlay]               [Mask-Aware Semantics]
```

---

## 2. Scope Boundaries

### In Scope
1. **Promptable Object Segmentation**: Bounding box, single positive point, multiple positive/negative points, and hybrid box+point prompts.
2. **Multimask Candidate Generation**: Generating and ranking alternative mask hypotheses (e.g. whole object vs sub-component).
3. **Thin Component Safeguarding**: Euclidean Distance Transform safeguards protecting delicate straps, clips, chair legs, and laces.
4. **Topological Hole Protection**: Hierarchy-based contour analysis preserving functional openings (mug/teapot handles, bracket bores).
5. **Soft Boundary Alpha Matting**: 3-level trimap generation and Guided Filter feathering for hair, fur, and fuzzy boundaries.
6. **Mask-Aware Semantic Analysis**: Recalculating photometric properties (colors, luminance, saturation) and oriented 2D aspect ratios strictly on foreground pixels.
7. **Interactive Revision Audit Stack**: Linear undo/redo stack recording `MaskRevision` contracts with immutable disk snapshots.
8. **Automated Testing & Benchmarks**: 67 automated tests passing 100%, 13 test category benchmarks.

### Out of Scope
1. Multi-view Structure-from-Motion (SfM) camera registration (Phase 01D).
2. Temporal video tracking across sequential frames (Phase 01D).
3. Dense multi-view stereo mesh reconstruction (Phase 02).

---

## 3. Directory & Component Mapping

| Subsystem Component | Implementation File | Responsibility |
| :--- | :--- | :--- |
| **Model Manager** | [model_manager.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/model_manager.py) | Checkpoint verification, device probing, and memory safety |
| **Prompt Manager** | [prompt_manager.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/prompt_manager.py) | Coordinate normalization, denormalization, and prompt packing |
| **FastSAM Adapter** | [sam_adapter.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/adapters/sam_adapter.py) | Zero-shot neural segmentation inference |
| **Classical Adapter**| [classical_adapter.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/adapters/classical_adapter.py) | Deterministic GrabCut offline baseline |
| **Mask Processor** | [mask_processor.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/mask_processor.py) | Binary thresholding, oriented bounding boxes, hole detection |
| **Component Preserver** | [component_preserver.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/component_preserver.py) | Thin structure protection via distance transforms |
| **Mask Validator** | [mask_validator.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/mask_validator.py) | Objective IoU, Dice, Boundary F1, and defect checks |
| **Mask Editor** | [mask_editor.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/mask_editor.py) | Undo/redo stack, brush strokes, polygon edits, audit trail |
| **Alpha Matting** | [alpha_matting.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/alpha_matting.py) | Soft boundary refinement using Guided Filter |
| **Foreground Extractor** | [foreground_extractor.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/foreground_extractor.py) | RGBA transparent cutouts, previews, and contour overlays |
| **Unified Segmenter**| [segmenter.py](file:///d:/My%20Projects/ObjectForgeAI/engines/segmentation/segmenter.py) | Core engine implementing `SegmentationEngine` contract |
| **CLI Tool** | [segment_object.py](file:///d:/My%20Projects/ObjectForgeAI/scripts/segment_object.py) | Command-line interface generating all 14 artifacts |
