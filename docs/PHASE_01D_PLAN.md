# ObjectForge AI — Phase 01D Implementation Plan
## Intelligent Video-to-3D Reconstruction and Motion Trajectory Integration

**Date:** November 2026  
**Engineering Team:** Antigravity AI Engineering Team  
**Status:** IMPLEMENTING  

---

## 1. Context & Objectives

Phase 01C.7 completed the still-photograph photogrammetric reconstruction pipeline (Sparse SfM $\to$ Dense MVS $\to$ Poisson Meshing $\to$ UV Unwrapping $\to$ PBR Material Baking).
Real-world users often capture physical objects using smartphone videos, handheld orbits, or turntable recordings rather than carefully timed discrete photographs.

However, continuous video streams pose distinct computer vision challenges:
1. **Severe Motion Blur:** Fast camera transitions introduce motion blur that corrupts feature detection and descriptor matching.
2. **High Redundancy & Stationary Frames:** Standard 30/60 fps video records 900–1800 frames per 30-second sweep, the majority of which have near-zero parallax or identical viewpoints.
3. **Tracking Failures & Object Occlusions:** During camera motion, dynamic background elements, shadows, or momentary occlusion of the physical object can cause feature drift or track loss.
4. **Mixed Modalities:** Users frequently submit a combination of sweeping video passes supplemented with high-resolution close-up still photos.

The primary objective of Phase 01D is to implement an intelligent, end-to-end video-to-3D reconstruction engine that transforms raw video recordings into calibrated keyframes, tracks target objects, handles tracking anomalies, feeds clean frames into the existing photogrammetry pipeline, and generates verified textured 3D assets (`.glb`, `.obj`, `.blend`).

---

## 2. System Architecture

```
                                    +--------------------------------+
                                    | Raw Video Evidence (.mp4, etc) |
                                    +---------------+----------------+
                                                    |
                                                    v
                                    +--------------------------------+
                                    | Video Decoder & Metadata Extr. |
                                    | (FPS, Timecode, Res, Codec)    |
                                    +---------------+----------------+
                                                    |
                                                    v
                                    +--------------------------------+
                                    | Frame-by-Frame Quality Filter  |
                                    | (Laplacian Blur, Exposure)     |
                                    +---------------+----------------+
                                                    |
                                                    v
                                    +--------------------------------+
                                    | Temporal Motion & Parallax     |
                                    | (Optical Flow, Baseline, ORB)  |
                                    +---------------+----------------+
                                                    |
                                                    v
                                    +--------------------------------+
                                    | Target Object Tracker          |
                                    | (Lucas-Kanade / CSRT / Occl.)  |
                                    +---------------+----------------+
                                                    |
                                                    v
                     +-------------------------------------------------------------+
                     | Selected Keyframe Collection (Single / Multi / Mixed)       |
                     +------------------------------+------------------------------+
                                                    |
                                                    v
                     +-------------------------------------------------------------+
                     | Existing Photogrammetry Pipeline                            |
                     |  - Segmentation & Masking (SAM 2.1 / FastSAM)               |
                     |  - Sparse Structure-from-Motion (PyCOLMAP / CV SfM)         |
                     |  - Dense Stereo MVS & Voxel Fusion (StereoSGBM)             |
                     |  - Screened Poisson Meshing & Manifold Cleanup              |
                     |  - UV Parameterization (Blender Smart UV / Conformal Box)   |
                     |  - Multi-View Optical Reprojection & PBR Baking             |
                     +------------------------------+------------------------------+
                                                    |
                                                    v
                     +-------------------------------------------------------------+
                     | Verified Assets: GLB, OBJ+MTL, Native BLEND, Preview Render |
                     +-------------------------------------------------------------+
```

---

## 3. Subsystem Breakdown

### 3.1 Video Ingestion & Decoding (`engines/video/video_decoder.py`)
- Ingests single or multiple video files (`.mp4`, `.mov`, `.avi`, `.webm`, `.mkv`).
- Extracts container & stream metadata (`VideoMetadata`): frame count, duration, framerate, resolution, codec, file size.
- Decodes frames with microsecond timestamp fidelity ($t = \text{frame\_idx} / \text{fps}$) preserving original orientation and color fidelity.

### 3.2 Intelligent Keyframe Selection (`engines/video/keyframe_selector.py`)
- **Sharpness Metric:** Evaluates modified Laplacian variance $\sigma^2(\nabla^2 I)$. Frames below adaptive threshold ($< \tau_{sharp}$) are rejected for motion blur.
- **Exposure Quality:** Checks mean luminance and shadow/highlight clipping; over/underexposed frames are discarded.
- **Temporal Parallax & Redundancy Filtering:**
  - Evaluates perceptual distance (dHash + color histogram intersection) against the previously accepted keyframe.
  - Computes inter-frame feature matches (ORB/SIFT) and average optical displacement.
  - Rejects stationary frames (displacement $< 15\text{ px}$) to prevent zero-baseline SfM degeneracy.
  - Ensures minimum angular / spatial separation while maintaining feature covisibility ($> 50$ inlier matches).
- **Profile Budgets:**
  - `QUICK`: 12–16 keyframes.
  - `STANDARD`: 20–30 keyframes.
  - `PROFESSIONAL`: 36–60 keyframes.

### 3.3 Target Tracking & Anomaly Detection (`engines/video/target_tracker.py`)
- Implements `packages.contracts.interfaces.ObjectTracker`.
- Initializes tracking from initial keyframe object detection (or user target prompt).
- Propagates target bounding box across video keyframes using Lucas-Kanade pyramidal optical flow (`cv2.calcOpticalFlowPyrLK`) with forward-backward error checking.
- Detects tracking failures:
  - Sudden IoU jumps or scale collapses.
  - Loss of tracked inlier points ($< 10$).
  - Boundary clipping (object moving out of camera frustum).
  - Flags occlusion intervals and generates actionable diagnostic guidance.

### 3.4 Master Video Reconstructor (`engines/video/video_reconstructor.py`)
- Orchestrates multi-video and mixed video+photo ingestion.
- Bridges selected keyframes and masks into `SparseReconstructor`, `DenseReconstructor`, and `TexturedReconstructor`.
- Produces `VideoReconstructionResult` containing complete metrics, keyframe logs, tracking stats, and Blender validation status.

### 3.5 Production CLI (`scripts/reconstruct_video.py`)
- Robust CLI with standard flags: `--input`, `--output`, `--profile`, `--target-prompt`, `--max-keyframes`, `--engine`, `--device`, `--no-blender`.
- Returns exit code 0 on success, exit code 1 on failure with actionable error reports.

---

## 4. Acceptance Criteria & Benchmark Strategy

- **TC01:** Real Physical Dice Orbital Video (turntable video derived from genuine physical multi-view photos).
- **TC02:** Tactical Flashlight Continuous Turntable Video (with target tracking and masking).
- **TC03:** Modern Chair Multi-Camera Video (combining multiple video recordings).
- **TC04:** Mixed Evidence (Video sequence supplemented with high-res still photos).
- **TC05:** Unsuitable Stationary Video (zero camera parallax rejection).
- **TC06:** Unsuitable Blurred / Tracking Failure Video (motion blur and tracking failure diagnosis).
- **Zero Regressions:** 133 baseline tests must pass with 100% success rate alongside new video unit and integration tests.
