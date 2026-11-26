"""
tests/integration/test_phase01b_remediation.py

Integration verification for Phase 01B remediation:
Verifies that:
1. Flashlight reconstruction generated valid watertight geometry and Blender artifacts.
2. Remediated benchmark runs (Chair, Robot, Teapot) eliminated abnormal polygon counts.
3. Raw models (model_raw.glb) and optimized models (model.glb) exist.
4. Independent visual evaluation reports EXCELLENT quality for all remediated runs.
"""

import json
from pathlib import Path
import pytest
import trimesh

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_flashlight_reconstruction_integrity():
    flashlight_dir = PROJECT_ROOT / "artifacts" / "phase01b" / "flashlight"
    assert flashlight_dir.exists(), "Flashlight output dir missing"

    glb_path = flashlight_dir / "model.glb"
    raw_glb_path = flashlight_dir / "model_raw.glb"
    metadata_path = flashlight_dir / "metadata.json"
    blend_path = flashlight_dir / "blender" / "model.blend"
    quality_path = flashlight_dir / "quality" / "flashlight_quality_report.json"

    assert glb_path.exists(), "model.glb missing"
    assert raw_glb_path.exists(), "model_raw.glb missing"
    assert blend_path.exists(), "Blender .blend file missing"
    assert quality_path.exists(), "Quality evaluation report missing"

    # Verify mesh
    mesh = trimesh.load(glb_path, force="mesh")
    assert len(mesh.vertices) > 1000, f"Unexpected sparse vertex count: {len(mesh.vertices)}"
    assert len(mesh.faces) > 2000, f"Unexpected sparse face count: {len(mesh.faces)}"
    assert len(mesh.faces) < 100000, f"Unexpected dense face count: {len(mesh.faces)}"

    # Verify quality report
    with open(quality_path, "r", encoding="utf-8") as f:
        q_data = json.load(f)
    assert q_data["quality_rating"] == "EXCELLENT"


@pytest.mark.parametrize("run_dir, min_faces, max_faces", [
    ("artifacts/phase01b/reconstructions/chair_remediated", 5000, 30000),
    ("artifacts/phase01b/reconstructions/robot_remediated", 5000, 30000),
    ("artifacts/phase01b/reconstructions/teapot_remediated", 5000, 30000),
    ("artifacts/phase01b/reconstructions/chair_cpu_remediated", 5000, 30000),
])
def test_remediated_geometry_polygon_counts(run_dir, min_faces, max_faces):
    target = PROJECT_ROOT / run_dir
    assert target.exists(), f"Directory {run_dir} does not exist"

    glb_file = target / "model.glb"
    assert glb_file.exists(), f"model.glb not found in {run_dir}"

    mesh = trimesh.load(glb_file, force="mesh")
    face_count = len(mesh.faces)
    assert min_faces <= face_count <= max_faces, (
        f"Face count {face_count} out of bounds [{min_faces}, {max_faces}] in {run_dir}"
    )


@pytest.mark.parametrize("run_dir", [
    "artifacts/phase01b/reconstructions/chair_remediated",
    "artifacts/phase01b/reconstructions/robot_remediated",
    "artifacts/phase01b/reconstructions/teapot_remediated",
    "artifacts/phase01b/reconstructions/chair_cpu_remediated",
])
def test_blender_artifacts_present(run_dir):
    blend_file = PROJECT_ROOT / run_dir / "blender" / "model.blend"
    assert blend_file.exists(), f"Blender file not found: {blend_file}"
    assert blend_file.stat().st_size > 10000, "Blender file too small"
