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
    assert len(schemas) == 30
    assert "EvidenceItem" in schemas
    assert "ReconstructionResult" in schemas
    assert "VisionInferenceResult" in schemas
    assert "TargetSelection" in schemas
    assert "ObjectCharacteristics" in schemas
    assert "SegmentationPrompt" in schemas
    assert "SegmentationCandidate" in schemas
    assert "MaskArtifact" in schemas
    assert "MaskRevision" in schemas
    assert "MaskQualityReport" in schemas
    assert "ForegroundExtractionResult" in schemas
    assert (tmp_path / "contracts_manifest.json").exists()


def test_phase01c3_segmentation_contracts():
    from packages.contracts.models import (
        SegmentationPrompt,
        SegmentationCandidate,
        MaskArtifact,
        MaskRevision,
        MaskQualityReport,
        ForegroundExtractionResult,
        SegmentationResult,
        SegmentationRequest,
        SegmentationBatchResult,
    )
    from packages.contracts.enums import (
        SegmentationPromptType,
        MaskOperationType,
        QualityRating,
    )

    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.COMBINED,
        bounding_box=(0.1, 0.2, 0.8, 0.9),
        points=[(0.5, 0.5), (0.2, 0.3)],
        point_labels=[1, 0],
    )
    assert prompt.prompt_type == SegmentationPromptType.COMBINED
    assert len(prompt.points) == 2

    cand = SegmentationCandidate(
        id="cand_001",
        candidate_index=0,
        predicted_iou=0.94,
        mask_uri="masks/cand_0.png",
        foreground_pixel_count=12500,
        foreground_ratio=0.15,
        is_selected=True,
    )
    assert cand.predicted_iou == 0.94
    assert cand.is_selected is True

    artifact = MaskArtifact(
        id="art_001",
        evidence_id="ev_001",
        binary_mask_uri="masks/binary.png",
        transparent_foreground_uri="cutouts/rgba.png",
        contour_overlay_uri="cutouts/contour.png",
        width=640,
        height=480,
        foreground_pixel_count=15000,
        foreground_ratio=0.0488,
        bounding_box_pixel=(50, 100, 300, 400),
        bounding_box_normalized=(0.104, 0.156, 0.625, 0.625),
        oriented_aspect_ratio=4.22,
    )
    assert artifact.oriented_aspect_ratio == 4.22

    rev = MaskRevision(
        revision_id="rev_001",
        operation=MaskOperationType.INITIAL_PREDICTION,
        description="FastSAM initial candidate",
        mask_uri="masks/binary.png",
    )
    assert rev.operation == MaskOperationType.INITIAL_PREDICTION

    q_rep = MaskQualityReport(
        is_empty=False,
        is_full_frame=False,
        foreground_pixel_count=15000,
        foreground_ratio=0.0488,
        boundary_complexity_score=0.82,
        connected_components_count=1,
        thin_structures_preserved=True,
        predicted_iou=0.92,
        quality_rating=QualityRating.EXCELLENT,
    )
    assert q_rep.is_empty is False
    assert q_rep.connected_components_count == 1

    fg_res = ForegroundExtractionResult(
        id="fg_001",
        evidence_id="ev_001",
        rgba_png_uri="cutouts/rgba.png",
        masked_preview_uri="cutouts/preview.png",
        dimensions=(640, 480),
    )
    assert fg_res.dimensions == (640, 480)

    seg_res = SegmentationResult(
        id="seg_001",
        evidence_id="ev_001",
        mask_uri="masks/binary.png",
        foreground_ratio=0.0488,
        confidence=0.95,
        primary_prompt=prompt,
        candidates=[cand],
        mask_artifact=artifact,
        quality_report=q_rep,
        revisions=[rev],
        foreground_extraction=fg_res,
    )
    dumped = seg_res.model_dump_json()
    loaded = SegmentationResult.model_validate_json(dumped)
    assert loaded.id == "seg_001"
    assert loaded.candidates[0].predicted_iou == 0.94


def test_phase01c2_vision_contracts():
    from packages.contracts.models import (
        ObjectCharacteristicItem,
        ObjectCharacteristics,
        TargetSelection,
        VisionInferenceResult,
    )
    from packages.contracts.enums import (
        ProvenanceSource,
        DetectionMethod,
        ComponentDetectionStatus,
        SelectionMode,
    )

    item = ObjectCharacteristicItem(
        property_name="dominant_color",
        value="#1A1A1A",
        source_type=ProvenanceSource.DIRECTLY_OBSERVED,
        confidence=0.95,
        uncertainty_notes="Direct k-means cluster extraction",
    )
    assert item.property_name == "dominant_color"
    assert item.source_type == ProvenanceSource.DIRECTLY_OBSERVED

    chars = ObjectCharacteristics(
        dominant_colors_rgb=[(26, 26, 26), (180, 180, 180)],
        dominant_colors_hex=["#1A1A1A", "#B4B4B4"],
        brightness_mean=0.35,
        saturation_mean=0.12,
        edge_density=0.18,
        aspect_ratio=2.4,
        highlight_ratio=0.03,
        background_contamination_risk="low",
        itemized_properties=[item],
    )
    assert chars.aspect_ratio == 2.4
    assert len(chars.dominant_colors_hex) == 2

    target_sel = TargetSelection(
        selected_detection_id="det_123",
        user_label="Tactical Flashlight",
        selection_mode=SelectionMode.USER_SELECTED,
        is_reversible=True,
    )
    assert target_sel.selected_detection_id == "det_123"

    vis_res = VisionInferenceResult(
        id="vis_001",
        evidence_id="ev_001",
        image_uri="datasets/custom/flashlight/images (4).jpg",
        image_width=640,
        image_height=640,
        device_used="cpu",
        model_name="yolov8s-worldv2",
        model_version="8.4.0",
        processing_duration_seconds=0.35,
    )
    dumped = vis_res.model_dump_json()
    loaded = VisionInferenceResult.model_validate_json(dumped)
    assert loaded.id == "vis_001"
    assert loaded.device_used == "cpu"
