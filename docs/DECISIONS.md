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
