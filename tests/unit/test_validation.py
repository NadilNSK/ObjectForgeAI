"""
Unit tests for mesh validation tool using Trimesh.
"""
from pathlib import Path
import pytest
from scripts.validate_mesh import validate_mesh


def test_validate_nonexistent_file():
    report = validate_mesh(Path("nonexistent_mesh_xyz.glb"))
    assert report["load_successful"] is False
    assert report["validation_passed"] is False
    assert len(report["errors"]) > 0


def test_validate_run001_mesh():
    mesh_path = Path("artifacts/reconstructions/run-001-chair-fast/model.glb")
    if not mesh_path.exists():
        pytest.skip("run-001 mesh not yet generated")
    
    report = validate_mesh(mesh_path)
    assert report["load_successful"] is True
    assert report["has_vertices"] is True
    assert report["has_faces"] is True
    assert report["vertex_count"] == 84
    assert report["face_count"] == 120
    assert report["has_finite_coordinates"] is True
    assert report["has_valid_face_indices"] is True
    assert report["has_surface_normals"] is True
    assert report["appearance_type"] == "vertex_color"
    assert report["is_watertight"] is True
    assert report["degenerate_face_count"] == 0
    assert report["validation_passed"] is True


def test_validate_run003_mesh():
    mesh_path = Path("artifacts/reconstructions/run-003-robot-fast/model.glb")
    if not mesh_path.exists():
        pytest.skip("run-003 mesh not yet generated")
    
    report = validate_mesh(mesh_path)
    assert report["load_successful"] is True
    assert report["vertex_count"] == 30
    assert report["face_count"] == 40
    assert report["validation_passed"] is True


def test_validate_run004_mesh():
    mesh_path = Path("artifacts/reconstructions/run-004-chair-cpu/model.glb")
    if not mesh_path.exists():
        pytest.skip("run-004 mesh not yet generated")
    
    report = validate_mesh(mesh_path)
    assert report["load_successful"] is True
    assert report["vertex_count"] == 2018
    assert report["face_count"] == 2832
    assert report["validation_passed"] is True
