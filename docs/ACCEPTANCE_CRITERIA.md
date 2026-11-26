# ObjectForge AI — Phase 01 Acceptance Criteria

The following acceptance criteria govern the sign-off of Phase 01. Each criterion must be marked with its verified status: `PASS`, `FAIL`, `BLOCKED`, or `NOT APPLICABLE`.

| ID | Criterion | Verification Method | Status |
| :--- | :--- | :--- | :--- |
| **AC01** | Actual hardware specifications are verified. | System diagnostic command inspection (`scripts/check_environment.py`). | In Progress |
| **AC02** | GPU and CUDA compatibility is tested. | `nvidia-smi` and PyTorch CUDA tensor allocation tests. | In Progress |
| **AC03** | At least one real pretrained reconstruction engine is installed and operational. | Model weight loading and forward pass execution. | Pending |
| **AC04** | At least one genuine image-to-3D inference completes successfully. | End-to-end execution on real input producing complete mesh. | Pending |
| **AC05** | A real polygon mesh is exported. | Inspection of output geometry files on disk. | Pending |
| **AC06** | The GLB file contains valid mesh geometry. | Parsing with Trimesh checking vertex count > 0 and face count > 0. | Pending |
| **AC07** | Colors or textures are preserved where supported, with the exact appearance type reported. | Material / vertex color inspection in Trimesh validation. | Pending |
| **AC08** | The GLB loads successfully using an independent compatible mesh loader. | Trimesh / Open3D headless loading validation. | Pending |
| **AC09** | Blender import is verified if Blender is available. | Blender headless script execution or documented manual steps if unavailable. | Pending |
| **AC10** | Performance and resource consumption are measured. | Peak VRAM, RAM, and latency metrics logged to JSON and CSV. | Pending |
| **AC11** | The selected engine has a reusable adapter and reconstruction CLI. | Clean OOP abstraction in `engines/base.py` and CLI in `scripts/reconstruct.py`. | Pending |
| **AC12** | Installation and execution are reproducible. | Pinned dependencies and automated PowerShell/Bash setup scripts. | Pending |
| **AC13** | Automated tests are executed and their results recorded. | Pytest test suite covering unit and integration tests. | Pending |
| **AC14** | Model licensing requirements are documented. | Source code and weight license audit in `docs/AI_ENGINE_COMPARISON.md`. | Pending |
| **AC15** | All unresolved blockers are clearly documented. | Phase 01 closeout reports with explicit risk register. | Pending |
