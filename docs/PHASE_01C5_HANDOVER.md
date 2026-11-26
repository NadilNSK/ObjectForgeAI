# ObjectForge AI — Phase 01C.5 Handover Specification
## Multi-View Camera Pose Estimation and Sparse Point Cloud Generation

### 1. Context & Starting Baseline
Phase 01C.4 (*Intelligent Evidence Quality Analyzer and Capture Guidance*) is complete with **87 passing automated tests**, 42 exported JSON schemas, and 16 modular engine interfaces.

### 2. Available Upstream Subsystems for Phase 01C.5
1. **Evidence Ingestion (`engines/evidence/ingestion.py`):**
   - Validates multi-view image sets and video keyframe extractions.
   - Preserves raw input files in original resolution.
2. **Quality Analyzer (`engines/evidence/quality_analyzer.py`):**
   - Evaluates frame sharpness, exposure clipping, and foreground occupancy.
   - Provides quality weightings for bundle adjustment prioritization.
3. **Multi-Image Covisibility Graph (`engines/evidence/multi_image.py`):**
   - Computes pairwise SIFT feature matches verified by RANSAC Fundamental Matrix.
   - Identifies connected components and covisibility density, filtering disconnected frames upfront.
4. **Foreground Segmentation (`engines/segmentation/`):**
   - FastSAM-s, SAM 2.1 Tiny, and GrabCut segmenters providing foreground masks to mask out dynamic or extraneous backgrounds during feature matching.

### 3. Scope & Objectives for Phase 01C.5
- **Primary Objective:** Implement an end-to-end multi-view camera pose estimator (Structure-from-Motion / SfM) that computes calibrated extrinsic 6DoF camera poses ($[\mathbf{R} \mid \mathbf{t}]$) and intrinsic matrices ($\mathbf{K}$) for all registerable views, generating a calibrated sparse 3D point cloud (`.ply`).
- **Core Deliverables:**
  1. `engines/photogrammetry/pose_estimator.py` implementing `packages.contracts.interfaces.CameraPoseEstimator`.
  2. Incremental or global SfM pipeline:
     - Epipolar two-view initialization with baseline verification.
     - Perspective-n-Point (PnP) resectioning for incremental image registration.
     - Triangulation of 3D tie points from multi-view feature tracks.
     - Local and global Bundle Adjustment (BA) minimizing reprojection error.
  3. Export sparse point cloud (`sparse_point_cloud.ply`) with colored 3D tie points and camera frustum positions.
  4. Camera pose and coverage report adhering to `CameraPose` and `CoverageReport` data contracts.
  5. CLI tool `scripts/estimate_poses.py`.
  6. Automated test suite achieving 100% pass rate with zero regressions.
