"""
Unit tests for visual reconstruction quality evaluator.
"""
from pathlib import Path
import pytest
import trimesh
from scripts.evaluate_quality import evaluate_reconstruction_quality


def test_quality_evaluator_underdense():
    # Create tiny 20-face mesh (simulating underdense defect)
    mesh = trimesh.creation.icosphere(subdivisions=0, radius=1.0)
    tmp_path = Path("artifacts/phase01b/quality_reports/test_underdense.glb")
    tmp_path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(tmp_path))

    dummy_img = Path("datasets/sample_inputs/chair.png")
    out_dir = Path("artifacts/phase01b/quality_reports/test_underdense_report")

    report = evaluate_reconstruction_quality(
        mesh_path=tmp_path,
        original_image_path=dummy_img,
        preprocessed_image_path=None,
        output_dir=out_dir,
        run_id="test_underdense"
    )
    assert report["quality_rating"] == "DEFECTIVE_UNDERDENSE"
    assert "Severe geometry collapse" in report["assessment_notes"][0]


def test_quality_evaluator_valid_mesh():
    # Use real generated Run-004 mesh
    mesh_path = Path("artifacts/reconstructions/run-004-chair-cpu/model.glb")
    if not mesh_path.exists():
        pytest.skip("run-004 model not present")

    dummy_img = Path("datasets/sample_inputs/chair.png")
    out_dir = Path("artifacts/phase01b/quality_reports/test_run004_report")

    report = evaluate_reconstruction_quality(
        mesh_path=mesh_path,
        original_image_path=dummy_img,
        preprocessed_image_path=Path("artifacts/reconstructions/run-004-chair-cpu/processed_input.png"),
        output_dir=out_dir,
        run_id="test_run004"
    )
    assert report["structural_metrics"]["vertex_count"] == 2018
    assert report["structural_metrics"]["face_count"] == 2832
    assert "comparison_sheet" in report["artifacts"]
    assert Path(report["artifacts"]["comparison_sheet"]).exists()
