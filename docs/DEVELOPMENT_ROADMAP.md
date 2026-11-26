# ObjectForge AI — Development Roadmap

## Phase 01: Technical Feasibility, Hardware Validation and AI Reconstruction Benchmarking (Current)
- Hardware diagnostics and environment verification.
- AI reconstruction engine comparative research.
- Baseline engine selection, configuration, and isolated environment setup.
- Low-VRAM inference profile design and memory profiling.
- Core CLI reconstruction pipeline (`scripts/reconstruct.py`).
- Engine adapter interface (`engines/base.py`).
- Real-world reconstruction experiments across multiple object categories.
- Mesh geometry and GLB validation (`scripts/validate_mesh.py`).
- Blender headless integration testing (`scripts/blender_validate.py`).
- Performance benchmarking and reporting.
- Automated unit and integration testing.

## Phase 02: Multi-View Reconstruction & Geometry Refinement
- Multi-view visual input support (stereo pairs, multi-angle captures).
- Pose estimation and view alignment integration (sparse COLMAP / dust3r).
- Geometry refinement, mesh decimation, and remeshing (quad/triangle optimization).
- UV unwrapping and high-resolution texture baking.

## Phase 03: Video Ingestion & Dense Photogrammetry Pipeline
- Video keyframe extraction, blur detection, and camera motion tracking.
- Hybrid pipeline integrating dense photogrammetry with neural priors.
- Continuous progress reporting and asynchronous task execution.

## Phase 04: Production Service & API Architecture
- FastAPI backend service with job queueing (Celery / Redis / RQ).
- Distributed worker support (local 4GB GPU + external high-VRAM worker dispatch).
- User authentication, asset library, and project management.

## Phase 05: Client Applications & Cloud Platform
- React / Next.js web application with 3D Three.js / WebGL viewport.
- Native Blender plugin for direct import.
- Cloud deployment (Docker, Kubernetes) and multi-GPU scheduling.
