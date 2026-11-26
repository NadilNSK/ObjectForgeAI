"""
tests/unit/test_contracts.py

Unit tests verifying versioned data contracts, validation rules,
and abstract engine interface contracts for Phase 01C.1 (AC15).
"""

import json
from datetime import datetime
from pathlib import Path
import pytest
from pydantic import ValidationError

from packages.contracts.enums import (
    ContractVersion,
    InputModality,
    OutputFormat,
    ReconstructionMode,
    CaptureQualityProfile,
    ProcessingStatus,
    ObjectCategory,
    MaterialType,
    SurfaceFinish,
    SymmetryType,
    QualityRating,
)
from packages.contracts.models import (
    EvidenceItem,
    EvidenceCollection,
    ObjectDetection,
    ObjectComponent,
    MaterialEstimate,
    ObjectAnalysis,
    SegmentationResult,
    TrackingResult,
    EvidenceQualityReport,
    CaptureRecommendation,
    CameraPose,
    CoverageReport,
    ReconstructionPlan,
    ReconstructionRequest,
    ProvenanceBreakdown,
    ReconstructionResult,
    AssetQualityReport,
    ExportedAsset,
)
from packages.contracts.interfaces import (
    BaseModularEngine,
    ObjectDetector,
    ObjectUnderstandingEngine,
    SegmentationEngine,
    ObjectTracker,
    EvidenceAnalyzer,
    CaptureGuidanceEngine,
    ReconstructionPlanner,
    CameraPoseEstimator,
    DenseReconstructionEngine,
    GenerativeReconstructionEngine,
    HybridReconstructionEngine,
    MeshProcessor,
    TextureProcessor,
    MaterialEstimator,
    QualityValidator,
    AssetExporter,
)
from packages.contracts.schema_export import export_all_schemas


def test_evidence_item_valid():
    item = EvidenceItem(
        id="ev_001",
        uri="datasets/custom/flashlight/images (4).jpg",
        filename="images (4).jpg",
        modality=InputModality.SINGLE_IMAGE,
        format="jpg",
        width=225,
        height=225,
        file_size_bytes=4718,
        checksum_sha256="abc123sha",
        is_primary_reference=True
    )
    assert item.contract_version == ContractVersion.V1_0
    assert item.width == 225
    assert item.is_primary_reference is True


def test_evidence_item_invalid_dimensions():
    with pytest.raises(ValidationError):
        EvidenceItem(
            id="ev_002",
            uri="test.jpg",
            filename="test.jpg",
            modality=InputModality.SINGLE_IMAGE,
            format="jpg",
            width=-10,  # Invalid
            height=200,
            file_size_bytes=1000,
            checksum_sha256="abc"
        )


def test_evidence_collection_serialization():
    item = EvidenceItem(
        id="ev_001",
        uri="test.jpg",
        filename="test.jpg",
        modality=InputModality.SINGLE_IMAGE,
        format="jpg",
        width=1000,
        height=1000,
        file_size_bytes=500000,
        checksum_sha256="abc"
    )
    col = EvidenceCollection(
        id="col_001",
        project_id="proj_001",
        items=[item],
        primary_reference_id="ev_001",
        capture_profile=CaptureQualityProfile.STANDARD,
        total_size_bytes=500000,
        is_validated=True
    )
    dumped = col.model_dump_json()
    loaded = EvidenceCollection.model_validate_json(dumped)
    assert loaded.id == "col_001"
    assert len(loaded.items) == 1
    assert loaded.items[0].id == "ev_001"


def test_object_detection_and_analysis():
    det = ObjectDetection(
        id="det_001",
        evidence_id="ev_001",
        label="LED Flashlight",
        category=ObjectCategory.TOOLS,
        confidence=0.96,
        bounding_box_2d=(0.1, 0.15, 0.9, 0.85),
        is_target=True,
        is_user_confirmed=True
    )
    assert det.is_target is True

    comp = ObjectComponent(
        id="comp_001",
        name="optical_lens",
        description="Convex acrylic front lens",
        confidence=0.92,
        is_required_for_completeness=True
    )

    mat = MaterialEstimate(
        primary_material=MaterialType.METALLIC_MATTE,
        surface_finish=SurfaceFinish.KNURLED,
        estimated_roughness=0.35,
        estimated_metallic=0.85,
        is_reflective=True,
        confidence=0.88
    )

    analysis = ObjectAnalysis(
        id="analysis_001",
        target_detection_id="det_001",
        detected_category=ObjectCategory.TOOLS,
        detailed_description="Tactical aluminum cylindrical LED flashlight with knurled barrel",
        symmetry=SymmetryType.RADIAL_CYLINDRICAL,
        components=[comp],
        material_estimate=mat,
        geometric_complexity_score=0.45
    )

    assert analysis.symmetry == SymmetryType.RADIAL_CYLINDRICAL
    assert len(analysis.components) == 1
    assert analysis.material_estimate.surface_finish == SurfaceFinish.KNURLED


def test_reconstruction_plan_and_request():
    plan = ReconstructionPlan(
        id="plan_001",
        project_id="proj_001",
        recommended_mode=ReconstructionMode.QUICK_AI,
        selected_mode=ReconstructionMode.QUICK_AI,
        target_quality=CaptureQualityProfile.QUICK,
        recommended_engine="triposr_v1",
        pipeline_steps=["segmentation", "triplane_synthesis", "marching_cubes", "optimization"],
        estimated_duration_seconds=30.0,
        estimated_vram_mb=3500
    )

    req = ReconstructionRequest(
        id="req_001",
        project_id="proj_001",
        evidence_collection_id="col_001",
        target_object_id="det_001",
        plan=plan,
        output_formats=[OutputFormat.GLB, OutputFormat.OBJ]
    )

    assert req.plan.recommended_engine == "triposr_v1"
    assert OutputFormat.GLB in req.output_formats


def test_reconstruction_result_and_quality_report():
    prov = ProvenanceBreakdown(
        percentage_evidence_observed=78.5,
        percentage_surface_interpolated=15.0,
        percentage_ai_estimated=6.5
    )
    assert (prov.percentage_evidence_observed + prov.percentage_surface_interpolated + prov.percentage_ai_estimated) == 100.0

    res = ReconstructionResult(
        id="res_001",
        request_id="req_001",
        status=ProcessingStatus.COMPLETED,
        primary_asset_uri="artifacts/phase01b/flashlight/model.glb",
        raw_mesh_uri="artifacts/phase01b/flashlight/model_raw.glb",
        blend_project_uri="artifacts/phase01b/flashlight/blender/model.blend",
        vertex_count=7670,
        face_count=15340,
        is_watertight=True,
        provenance=prov
    )
    assert res.is_watertight is True
    assert res.face_count == 15340

    q_rep = AssetQualityReport(
        id="qrep_001",
        result_id="res_001",
        silhouette_iou=0.985,
        silhouette_precision=0.992,
        silhouette_recall=0.993,
        is_watertight=True,
        main_component_ratio=1.0,
        quality_rating=QualityRating.EXCELLENT
    )
    assert q_rep.quality_rating == QualityRating.EXCELLENT


def test_abstract_interfaces_cannot_be_instantiated():
    """Verify that all 16 modular engine interfaces are true abstract base classes."""
    interfaces = [
        ObjectDetector,
        ObjectUnderstandingEngine,
        SegmentationEngine,
        ObjectTracker,
        EvidenceAnalyzer,
        CaptureGuidanceEngine,
        ReconstructionPlanner,
        CameraPoseEstimator,
        DenseReconstructionEngine,
        GenerativeReconstructionEngine,
        HybridReconstructionEngine,
        MeshProcessor,
        TextureProcessor,
        MaterialEstimator,
        QualityValidator,
        AssetExporter,
    ]

    for iface in interfaces:
        with pytest.raises(TypeError):
            iface()  # Direct instantiation of abstract class must raise TypeError


def test_schema_export_utility(tmp_path):
    schemas = export_all_schemas(tmp_path)
    assert len(schemas) == 18
    assert "EvidenceItem" in schemas
    assert "ReconstructionResult" in schemas
    assert (tmp_path / "contracts_manifest.json").exists()
