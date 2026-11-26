# ObjectForge AI — Project Architecture

## High-Level System Architecture

```mermaid
flowchart TD
    subgraph Inputs [Multimodal Inputs]
        IMG1[Single Image]
        IMGN[Multi-View Images]
        VID[Turntable / Video]
    end

    subgraph Preprocessing [Input Ingestion & Preprocessing]
        ORIENT[Orientation Correction]
        REMBG[Background Removal / Alpha Matting]
        CROP[Centering & Square Padding]
    end

    subgraph CoreEngine [Reconstruction Engine Layer]
        ADAPTER[Engine Adapter Interface]
        TRIPOSR[TripoSR Engine]
        SF3D[Stable Fast 3D Adapter - Future]
        MULTIVIEW[Multi-View Fusion Adapter - Future]
    end

    subgraph PostProcessing [Geometry & Material Processing]
        MC[Marching Cubes / FlexiCubes Mesh Extraction]
        COLOR[Vertex Color / Texture Baking]
        SIMP[Mesh Simplification / Normal Smoothing]
    end

    subgraph Validation [Validation & Interoperability]
        TRIMESH[Trimesh Validation Suite]
        BLENDER[Blender Headless Import & Render]
    end

    subgraph Exports [Output Formats]
        GLB[.GLB]
        OBJ[.OBJ + MTL]
        BLEND[.BLEND]
    end

    Inputs --> Preprocessing
    Preprocessing --> CoreEngine
    CoreEngine --> PostProcessing
    PostProcessing --> Validation
    Validation --> Exports
```

## Architectural Components

### 1. Ingestion & Preprocessor
Normalizes incoming visual data:
- Exif orientation normalization.
- High-quality foreground segmentation (rembg / BiRefNet / RMBG).
- Aspect-ratio preserving padding, resizing to standardized model tensor sizes (e.g. 512x512).

### 2. Engine Abstraction Layer (`engines/base.py` & `packages/contracts/interfaces.py`)
Decouples application logic from specific neural networks and photogrammetry packages. Defines standard interfaces:
- `BaseReconstructionEngine`: Foundation adapter protocol for initializing, executing, and tearing down engines.
- `packages.contracts.interfaces`: 16 modular abstract base interfaces covering detection, understanding, segmentation, tracking, evidence analysis, capture guidance, pose estimation, dense reconstruction, generative models, hybrid fusion, mesh optimization, texture baking, material estimation, quality validation, and asset exporting.

### 3. Full-Stack Web Architecture & Monorepo
Documented in detail in [docs/WEB_APPLICATION_ARCHITECTURE.md](file:///d:/My%20Projects/ObjectForgeAI/docs/WEB_APPLICATION_ARCHITECTURE.md):
- Next.js 15 App Router frontend with Three.js / React Three Fiber interactive 3D viewport.
- FastAPI asynchronous gateway with JWT/OAuth2 authentication and WebSocket job streaming.
- Redis task queue with decoupled background compute workers (Celery/ARQ) supporting local low-VRAM execution and remote GPU scaling.
- PostgreSQL 16 relational database and MinIO S3-compatible persistent asset storage.
- 18 versioned data contracts in `packages/contracts/models.py` with automated JSON Schema export.
- `EngineCapabilities`: Defines supported inputs (single-image, multi-view, video), outputs (vertex colors, UV texture maps, PBR materials), and compute hardware.
- `InferenceProfile`: Pre-tuned configurations for low-VRAM (4GB), balanced, and high-quality processing.

### 3. Geometry & Mesh Validation (`scripts/validate_mesh.py`)
Verifies that generated assets represent true manifold or visual polygonal meshes:
- Non-zero vertices and faces.
- Finite coordinates, non-degenerate triangles.
- Bounding box scaling and centering.
- Surface normal integrity and manifoldness/watertightness evaluation.

### 4. Downstream Export & Interoperability
Ensures compliance with standard 3D asset loaders (Khronos GLTF/GLB specification, Wavefront OBJ, Blender `.blend`).
