# ObjectForge AI — Architecture Decision Records (ADRs)

## ADR-001: Selection of TripoSR as Phase 01 Baseline Reconstruction Engine
- **Status:** Approved
- **Context:** ObjectForge AI requires a pretrained feed-forward 3D reconstruction model capable of running on a consumer laptop equipped with an NVIDIA RTX 3050 Laptop GPU (4 GB VRAM) and 32 GB system RAM under Windows 11.
- **Alternatives Considered:**
  1. *Stable Fast 3D (SF3D):* High quality UV textures, but requires custom CUDA extensions and significantly higher VRAM (~8-12 GB recommended).
  2. *InstantMesh:* Excellent multi-view synthesis, but requires large diffusion UNet checkpoints exceeding 4 GB VRAM without heavy quantization.
  3. *Hunyuan3D-2:* State-of-the-art geometry, but minimum requirements exceed 16-24 GB VRAM.
  4. *TRELLIS:* Structured latent representation with high VRAM requirements (>12 GB).
  5. *COLMAP / Meshroom:* Classical photogrammetry requires multi-view sets (20-100 photos) and cannot reconstruct from single images.
  6. *TripoSR:* Lightweight transformer-based feed-forward architecture (~1.5 GB model weights), standard PyTorch implementation, supports chunked NeRF/isosurface evaluation, runs efficiently in fp16, and can operate within ~3-4 GB VRAM.
- **Decision:** Select TripoSR (`stabilityai/TripoSR`) as the primary Phase 01 baseline engine.
- **Consequences:** Provides fast single-image to 3D mesh reconstruction with vertex colors. Texture baking into UV maps will be addressed in subsequent phases.

## ADR-002: Python 3.12 Runtime and PyTorch CUDA Configuration
- **Status:** Approved
- **Context:** The system hosts Python 3.14 (system default), Python 3.13, and Python 3.12. PyTorch CUDA wheels currently offer mature, stable prebuilt binaries for Python 3.12 on Windows with CUDA 12.1/12.4.
- **Decision:** Standardize on Python 3.12 (`py -3.12`) with an isolated virtual environment (`.venv`) and PyTorch with CUDA 12.1 / 12.4.
- **Consequences:** Avoids building PyTorch or C++ extensions from source while ensuring full CUDA acceleration and package stability.

## ADR-003: Adapter-Based Engine Architecture
- **Status:** Approved
- **Context:** The platform must not couple its core pipeline to a single neural network architecture.
- **Decision:** Define `BaseReconstructionEngine` in `engines/base.py` as an abstract interface. Implement `TripoSREngineAdapter` as the concrete provider for Phase 01.
- **Consequences:** Allows adding SF3D, TRELLIS, or cloud remote engines in future phases without rewriting preprocessing, validation, or CLI layers.

## ADR-004: State_Dict Key Mapping for Backward-Compatible ViT Loading
- **Status:** Approved
- **Context:** The upstream TripoSR checkpoint was serialized in early 2024 using HuggingFace Transformers 4.38 (`encoder.layer.*`). When loaded in modern Transformers (5.x / 4.49+), ViT layer keys follow the unified `layers.*` structure, causing 200 key mismatches during `load_state_dict`.
- **Decision:** Implement a dynamic backward-compatible tensor key mapper in `engines/triposr_adapter.py` that maps legacy ViT query/key/value/mlp names directly to the active model architecture.
- **Consequences:** Restores 100% exact weight loading for official `stabilityai/TripoSR` checkpoints on modern Python environments with zero missing or unexpected keys.

## ADR-005: Decoupled Multi-Budget Mesh Optimization Pipeline
- **Status:** Approved
- **Context:** Raw marching cubes output can contain floating satellite clusters or high facet density that degrades real-time rendering.
- **Decision:** Implement `MeshOptimizer` in `engines/mesh_optimizer.py` offering configurable polygon budgets (`RAW`, `PREVIEW`, `STANDARD`, `DETAILED`, `HIGH_QUALITY`), noise cluster filtering, and quadric decimation via `fast_simplification` while preserving vertex colors. Export both `model_raw.glb` and `model.glb` to maintain raw asset traceability.
- **Consequences:** Ensures downstream 3D applications receive clean, compact meshes while preserving raw reconstruction data for auditing.

## ADR-006: Headless Portable Blender 4.2 LTS Integration
- **Status:** Approved
- **Context:** Blender official web downloads are gated by Cloudflare anti-bot challenges that fail CLI package managers like winget.
- **Decision:** Source and extract the official standalone portable Blender 4.2.0 (LTS) release from the Clarkson University academic mirror (`mirror.clarkson.edu`) into `tools/blender/`.
- **Consequences:** Enables completely standalone, headless, scriptable Blender validation without requiring administrative UAC prompts or external network dependencies during inference.

## ADR-007: Independent Silhouette IoU Quality Evaluation Architecture
- **Status:** Approved
- **Context:** Successful mesh serialization does not prove semantic reconstruction fidelity (e.g. Phase 01 meshes passed serialization despite having 40 faces or 17.5M faces).
- **Decision:** Author `scripts/evaluate_quality.py` to independently compute silhouette IoU, precision, recall, and topology cohesion against the segmented foreground ground-truth mask.
- **Consequences:** Automates defect detection, separating structural topology validation from semantic reconstruction fidelity.

## ADR-008: Ground-Truth Hardware Reporting and Low-VRAM CPU Fallback Certification
- **Status:** Approved
- **Context:** Upstream PyTorch CUDA wheel downloads from `download.pytorch.org` experienced severe ISP rate-limiting (~0.36 MB/s, 1.9h download), while discrete GPU hardware was verified via NVIDIA Driver 537.70.
- **Decision:** Strictly adhere to Ground-Truth Rules: never fabricate GPU benchmarks, record CPU inference accurately, verify memory safety under 4 GB limits, and create `.venv_gpu` with Python 3.12 for offline CUDA wheel installation.
- **Consequences:** Preserves 100% engineering integrity and ensures the platform is certified for low-VRAM and CPU-only consumer workstations.

