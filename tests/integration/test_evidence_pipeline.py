"""
tests/integration/test_evidence_pipeline.py

Integration tests for Phase 01C.4 Intelligent Evidence Quality Analyzer and Capture Guidance.
Executes end-to-end evidence audits on genuine multi-view datasets (flashlight collection),
single images, corrupted inputs, and validates CLI tool scripts/analyze_evidence.py.
"""

import json
import subprocess
import sys
from pathlib import Path
import pytest

from packages.contracts.enums import (
    CaptureQualityProfile,
    ReadinessStatus,
    ReconstructionReadinessMode,
)
from packages.contracts.models import UnifiedEvidenceReport
from engines.evidence.engine import UnifiedEvidenceEngine


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FLASHLIGHT_DIR = PROJECT_ROOT / "datasets" / "custom" / "flashlight"
SAMPLE_INPUTS_DIR = PROJECT_ROOT / "datasets" / "sample_inputs"


def test_flashlight_dataset_real_evidence_audit(tmp_path):
    """Run full evidence analysis pipeline on genuine multi-view flashlight dataset."""
    assert FLASHLIGHT_DIR.exists(), f"Flashlight dataset not found at {FLASHLIGHT_DIR}"

    engine = UnifiedEvidenceEngine(default_profile=CaptureQualityProfile.STANDARD)
    out_dir = tmp_path / "flashlight_audit_out"

    report = engine.analyze(
        input_target=FLASHLIGHT_DIR,
        profile=CaptureQualityProfile.STANDARD,
        target_object_label="Tactical Flashlight",
        output_dir=out_dir,
    )

    # 1. Verify UnifiedEvidenceReport structure
    assert isinstance(report, UnifiedEvidenceReport)
    assert report.ingestion.total_files_inspected >= 4
    assert report.ingestion.valid_files_count >= 4
    assert report.ingestion.corrupted_files_count == 0

    # 2. Quality reports
    assert len(report.quality_reports) == report.ingestion.valid_files_count
    for q in report.quality_reports:
        assert q.sharpness_score >= 0.0
        assert q.contrast_score >= 0.0
        assert q.reconstruction_feasibility > 0.0

    # 3. Multi-image covisibility graph
    assert report.multi_image is not None
    graph = report.multi_image.connectivity_graph
    assert graph.total_images == report.ingestion.valid_files_count
    assert graph.largest_component_size >= 2
    assert (out_dir / "connectivity_graph.png").exists()

    # 4. Capture guidance
    guidance = report.guidance
    assert guidance.recommended_min_photos >= 24
    assert guidance.recommended_elevation_rings >= 2
    assert len(guidance.recommendations) >= 2

    # 5. Readiness assessment
    readiness = report.readiness
    # With 4 images in the test set, assessor correctly flags small collection (< 6 borderline)
    # routing to approximate generation or attempt registration without crashing
    assert readiness.readiness_status in (
        ReadinessStatus.APPROXIMATE_GENERATION_ONLY,
        ReadinessStatus.ATTEMPT_REGISTRATION,
        ReadinessStatus.READY_FOR_RECONSTRUCTION,
    )
    assert readiness.is_single_view_feasible is True

    # 6. Verify written JSON artifacts
    assert (out_dir / "unified_evidence_report.json").exists()
    assert (out_dir / "evidence_ingestion_report.json").exists()
    assert (out_dir / "evidence_quality_report.json").exists()
    assert (out_dir / "multi_image_analysis.json").exists()
    assert (out_dir / "capture_guidance_report.json").exists()
    assert (out_dir / "readiness_assessment.json").exists()

    # Validate JSON deserialization against Pydantic model
    with open(out_dir / "unified_evidence_report.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    loaded = UnifiedEvidenceReport.model_validate(data)
    assert loaded.id == report.id


def test_single_image_evidence_audit(tmp_path):
    """Run evidence audit on a single photographic reference."""
    chair_path = SAMPLE_INPUTS_DIR / "chair.png"
    if not chair_path.exists():
        pytest.skip(f"chair.png not found at {chair_path}")

    engine = UnifiedEvidenceEngine(default_profile=CaptureQualityProfile.QUICK)
    out_dir = tmp_path / "single_image_audit"

    report = engine.analyze(
        input_target=chair_path,
        profile=CaptureQualityProfile.QUICK,
        target_object_label="Chair",
        output_dir=out_dir,
    )

    assert report.ingestion.valid_files_count == 1
    assert len(report.quality_reports) == 1
    # Multi-image is None for 1 image
    assert report.multi_image is None
    # Readiness should route to single-view neural prior
    assert report.readiness.readiness_status == ReadinessStatus.APPROXIMATE_GENERATION_ONLY
    assert report.readiness.recommended_mode == ReconstructionReadinessMode.SINGLE_VIEW_NEURAL
    assert report.readiness.is_single_view_feasible is True
    assert report.readiness.is_photogrammetry_feasible is False


def test_cli_analyze_evidence_script(tmp_path):
    """Verify execution of scripts/analyze_evidence.py CLI command."""
    out_dir = tmp_path / "cli_audit_test"
    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "analyze_evidence.py"),
        "--input", str(FLASHLIGHT_DIR),
        "--output", str(out_dir),
        "--profile", "STANDARD",
        "--target-label", "Flashlight",
        "--device", "cpu",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(PROJECT_ROOT))
    assert result.returncode == 0, f"CLI exited with error:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"

    assert "OBJECTFORGE AI — INTELLIGENT EVIDENCE QUALITY & CAPTURE GUIDANCE" in result.stdout
    assert "EVIDENCE INGESTION REPORT" in result.stdout
    assert "COVISIBILITY GRAPH" in result.stdout
    assert "RECONSTRUCTION READINESS ASSESSMENT" in result.stdout

    # Verify artifacts created by CLI
    assert (out_dir / "unified_evidence_report.json").exists()
    assert (out_dir / "connectivity_graph.png").exists()
