"""
Integration tests for the end-to-end ObjectForge AI reconstruction pipeline.
"""
from pathlib import Path
import json
import pytest
from scripts.validate_mesh import validate_mesh


def test_all_reconstruction_runs_present():
    expected_runs = [
        "run-001-chair-fast",
        "run-002-teapot-balanced",
        "run-003-robot-fast",
        "run-004-chair-cpu",
    ]
    base_dir = Path("artifacts/reconstructions")
    for run in expected_runs:
        run_path = base_dir / run
        assert run_path.exists(), f"Missing run directory: {run_path}"
        assert (run_path / "model.glb").exists(), f"Missing model.glb in {run_path}"
        assert (run_path / "model.obj").exists(), f"Missing model.obj in {run_path}"
        assert (run_path / "metadata.json").exists(), f"Missing metadata.json in {run_path}"
        assert (run_path / "validation.json").exists(), f"Missing validation.json in {run_path}"
        assert (run_path / "reconstruction.log").exists(), f"Missing reconstruction.log in {run_path}"


def test_reconstruction_metadata_schema():
    base_dir = Path("artifacts/reconstructions")
    for run_dir in base_dir.iterdir():
        if not run_dir.is_dir() or not (run_dir / "metadata.json").exists():
            continue
        with open(run_dir / "metadata.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        
        assert "engine" in data
        assert "input_image" in data
        assert "profile" in data
        assert "device_used" in data
        assert "vertices" in data
        assert "faces" in data
        assert "appearance_type" in data
        assert "glb_size_bytes" in data
        assert "metrics" in data
        assert data["vertices"] > 0
        assert data["faces"] > 0
        assert data["glb_size_bytes"] > 0


def test_benchmark_files_consistent():
    csv_path = Path("benchmarks/phase01_results.csv")
    json_path = Path("benchmarks/phase01_results.json")
    assert csv_path.exists()
    assert json_path.exists()

    with open(json_path, "r", encoding="utf-8") as f:
        bench_data = json.load(f)
    assert len(bench_data["runs"]) == 4
    for r in bench_data["runs"]:
        assert r["mesh_metrics"]["validation_passed"] is True
