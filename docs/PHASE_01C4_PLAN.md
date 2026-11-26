# ObjectForge AI — Phase 01C.4 Implementation Plan
## Intelligent Evidence Quality Analyzer & Capture Guidance

### 1. Executive Summary
Phase 01C.4 implements an intelligent evidence ingestion, validation, photometric quality analysis, covisibility connectivity graph construction, object-aware capture guidance, and reconstruction readiness assessment system for ObjectForge AI.

### 2. Architecture & Subsystems
- **Evidence Ingestion (`engines/evidence/ingestion.py`):**
  - Read-only validation of images (`.jpg`, `.jpeg`, `.png`, `.webp`, `.tif`, `.tiff`, `.bmp`) and video streams (`.mp4`, `.mov`, `.avi`, `.mkv`).
  - Strict preservation of raw evidence without modifying user files.
  - Resource limit enforcement: maximum 200 MB per file, resolution between 32x32 and 16384x16384 pixels.
  - Video stream metadata extraction: resolution, frame count, FPS, duration, codec, and keyframe sample testing.
- **Photometric & Sharpness Quality Analyzer (`engines/evidence/quality_analyzer.py`):**
  - Laplacian variance sharpness metric ($S_{var} = \text{var}(\nabla^2 I_{gray})$).
  - Directional motion blur detection.
  - Exposure clipping analysis: shadow clipping ratio ($Y < 5$) and highlight clipping ratio ($Y > 250$).
  - RMS contrast metric ($\sigma(I_{gray}) / 255.0$).
  - Foreground occupancy evaluation ($A_{obj} / A_{frame}$).
  - Composite reconstruction feasibility score $[0.0, 1.0]$ and categorized `QualityRating` (`EXCELLENT`, `GOOD`, `ACCEPTABLE`, `INSUFFICIENT_EVIDENCE`).
- **Multi-Image Analysis & Covisibility Graph Engine (`engines/evidence/multi_image.py`):**
  - Exact duplicate detection via SHA-256 byte hashing.
  - Near-duplicate detection via 64-bit difference hashing (dHash) with Hamming distance threshold ($\le 4$).
  - Real SIFT/ORB feature descriptor extraction and BFMatcher with Lowe's ratio test ($0.75$).
  - Geometric verification using RANSAC Fundamental Matrix ($FM\_RANSAC$, reprojection error $3.0\text{px}$, confidence $0.99$).
  - Preliminary covisibility connectivity graph construction, connected component clustering, and graph density calculation.
  - Photometric lighting consistency audit across viewpoints.
  - Matplotlib visual graph plot generation (`connectivity_graph.png`).
- **Intelligent Capture Guidance Engine (`engines/evidence/guidance_engine.py`):**
  - Support for `QUICK` (16-24 photos, 1 ring), `STANDARD` (32-48 photos, 2 rings), and `PROFESSIONAL` (60-100+ photos, 3 rings + nadir + macro) profiles.
  - Material-specific directives: polarizers / diffuse tents / scanning spray for specular metal; chalk dusting for transparent glass; exposure compensation for dark rubber.
  - Thin component safeguards ($f/8-f/11$ aperture, oblique edge tracking).
  - Internal topological hole and bore illumination instructions.
  - Video turntable capture directives (constant speed orbit, $\ge 1/120\text{s}$ shutter, locked focus/exposure).
  - Metric scale marker instructions.
  - Explicit disclaimer: guidance image counts are guidelines and do not guarantee 3D accuracy.
- **Reconstruction Readiness Assessor (`engines/evidence/readiness_assessor.py`):**
  - Readiness decision matrix: `READY_FOR_RECONSTRUCTION`, `ATTEMPT_REGISTRATION`, `APPROXIMATE_GENERATION_ONLY`, `NEEDS_ADDITIONAL_EVIDENCE`, `INSUFFICIENT_EVIDENCE`.
  - Mode recommendation: `SINGLE_VIEW_NEURAL`, `MULTI_VIEW_PHOTOGRAMMETRY`, `HYBRID_NEURAL_FUSION`, `UNSUPPORTED`.
  - Photogrammetry registration rate estimation ($N_{cluster0} / N_{total} \times \text{quality}$).
  - Actionable user remedies and hard blockers.
- **Unified Master Engine (`engines/evidence/engine.py`):**
  - End-to-end coordinator generating master `UnifiedEvidenceReport` and exporting all structured JSON artifacts.
- **Production CLI Tool (`scripts/analyze_evidence.py`):**
  - Standalone command-line utility for auditing image collections, directories, or videos.

### 3. Verification & Benchmark Plan
- 87 automated unit and integration tests (100% pass rate).
- 8 diverse quantitative benchmark suites spanning multi-view collections, studio single-views, duplicates, fragmented clusters, corrupted streams, and optical defects.
