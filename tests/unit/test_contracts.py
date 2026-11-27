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
    VideoMetadata,
    KeyframeInfo,
    VideoReconstructionResult,
    HybridAlignmentMetrics,
    GeometryComparisonMetrics,
    HybridReconstructionResult,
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
    assert len(schemas) == 63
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
    assert "AdaptiveEngineSelection" in schemas
    assert "SegmentationSuitabilityReport" in schemas
    assert "EvidenceIngestionItemReport" in schemas
    assert "EvidenceIngestionReport" in schemas
    assert "PairwiseMatch" in schemas
    assert "ConnectivityCluster" in schemas
    assert "ConnectivityGraphReport" in schemas
    assert "LightingConsistencyReport" in schemas
    assert "MultiImageAnalysisReport" in schemas
    assert "CaptureGuidanceReport" in schemas
    assert "ReconstructionReadinessReport" in schemas
    assert "UnifiedEvidenceReport" in schemas
    assert "SparsePoint" in schemas
    assert "SparseReconstructionResult" in schemas
    assert "DensePoint" in schemas
    assert "MeshGeometryMetrics" in schemas
    assert "DenseReconstructionResult" in schemas
    assert "TextureAtlasInfo" in schemas
    assert "TexturedReconstructionResult" in schemas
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


def test_phase01c4_evidence_contracts():
    from packages.contracts.enums import (
        ReadinessStatus,
        ReconstructionReadinessMode,
        DefectSeverity,
        CaptureQualityProfile,
        ObjectCategory,
    )
    from packages.contracts.models import (
        EvidenceIngestionItemReport,
        EvidenceIngestionReport,
        PairwiseMatch,
        ConnectivityCluster,
        ConnectivityGraphReport,
        LightingConsistencyReport,
        MultiImageAnalysisReport,
        CaptureGuidanceReport,
        ReconstructionReadinessReport,
        UnifiedEvidenceReport,
        CaptureRecommendation,
    )

    # Ingestion report
    item_report = EvidenceIngestionItemReport(
        evidence_id="ev_001",
        file_path="datasets/custom/flashlight/images (4).jpg",
        is_valid=True,
        file_format="jpg",
        file_size_bytes=4718,
        width=225,
        height=225,
        channels=3,
        orientation_exif=1,
        is_corrupted=False,
        is_video=False,
    )
    assert item_report.is_valid is True

    ingestion_report = EvidenceIngestionReport(
        total_files_inspected=1,
        valid_files_count=1,
        corrupted_files_count=0,
        rejected_files_count=0,
        items=[item_report],
    )
    assert ingestion_report.total_files_inspected == 1

    # Pairwise match and connectivity graph
    pair = PairwiseMatch(
        image_a_id="img_1",
        image_b_id="img_2",
        raw_matches_count=120,
        inlier_matches_count=75,
        inlier_ratio=0.625,
        is_connected=True,
        geometric_verification_model="fundamental_matrix_ransac",
    )
    assert pair.is_connected is True

    cluster = ConnectivityCluster(
        cluster_id=0,
        image_ids=["img_1", "img_2"],
        is_largest_component=True,
    )
    assert cluster.cluster_id == 0

    graph_report = ConnectivityGraphReport(
        total_images=2,
        connected_pairs_count=1,
        covisibility_density=1.0,
        clusters=[cluster],
        largest_component_size=2,
        isolated_image_ids=[],
        has_multiple_clusters=False,
    )
    assert graph_report.connected_pairs_count == 1

    lighting = LightingConsistencyReport(
        mean_luminance_variance=12.5,
        color_temp_variance=5.0,
        is_consistent=True,
        outlier_image_ids=[],
    )
    assert lighting.is_consistent is True

    multi_img = MultiImageAnalysisReport(
        total_images=2,
        exact_duplicates_count=0,
        exact_duplicate_groups=[],
        near_duplicates_count=0,
        near_duplicate_pairs=[],
        lighting_consistency=lighting,
        connectivity_graph=graph_report,
    )
    assert multi_img.total_images == 2

    guidance = CaptureGuidanceReport(
        profile=CaptureQualityProfile.STANDARD,
        target_object_label="Tactical Flashlight",
        detected_category=ObjectCategory.TOOLS,
        recommended_min_photos=24,
        recommended_max_photos=48,
        recommended_elevation_rings=2,
        material_advice=["Polarizer or matte spray recommended for specular surface."],
        thin_component_advice=["Ensure lanyard loop has close-up oblique coverage."],
        aperture_cavity_advice=["Light interior lens reflector with diffuse fill."],
        video_capture_advice=["Slow continuous orbit, 60fps."],
        metric_scale_advice="Include millimeter calibration target.",
        recommendations=[
            CaptureRecommendation(
                step_number=1,
                title="Horizontal Ring 15 deg",
                instruction="Capture 360-degree orbital sequence at 15-degree elevation.",
                target_viewpoint="orbit_15_deg",
                is_mandatory=True,
            )
        ],
    )
    assert guidance.recommended_min_photos == 24

    readiness = ReconstructionReadinessReport(
        readiness_status=ReadinessStatus.READY_FOR_RECONSTRUCTION,
        recommended_mode=ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY,
        is_single_view_feasible=True,
        is_photogrammetry_feasible=True,
        is_hybrid_feasible=True,
        readiness_reasons=["Dense covisibility graph with >70% inlier ratio."],
        blockers=[],
        actionable_user_steps=[],
        estimated_photogrammetry_registration_rate=0.95,
    )
    assert readiness.readiness_status == ReadinessStatus.READY_FOR_RECONSTRUCTION

    unified = UnifiedEvidenceReport(
        id="unif_001",
        project_id="proj_test",
        ingestion=ingestion_report,
        quality_reports=[],
        multi_image=multi_img,
        guidance=guidance,
        readiness=readiness,
    )
    dumped = unified.model_dump_json()
    loaded = UnifiedEvidenceReport.model_validate_json(dumped)
    assert loaded.id == "unif_001"
    assert loaded.readiness.recommended_mode == ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY


def test_phase01d_video_contracts():
    """Verify serialization and validation of Phase 01D Video contracts."""
    meta = VideoMetadata(
        video_id="vid_001",
        filename="orbit_dice.mp4",
        filepath="datasets/videos/orbit_dice.mp4",
        duration_seconds=12.5,
        frame_count=375,
        fps=30.0,
        resolution=(1920, 1080),
        codec="h264",
        file_size_bytes=10485760,
    )
    assert meta.duration_seconds == 12.5
    assert meta.fps == 30.0

    kf = KeyframeInfo(
        keyframe_id="kf_001",
        video_id="vid_001",
        frame_index=15,
        timestamp_seconds=0.5,
        sharpness_score=142.8,
        exposure_score=118.5,
        parallax_score=34.2,
        filepath="artifacts/keyframes/kf_001.png",
        is_selected=True,
    )
    assert kf.sharpness_score == 142.8

    res = VideoReconstructionResult(
        id="vrec_001",
        status=ProcessingStatus.COMPLETED,
        source_videos=[meta],
        total_extracted_frames=375,
        selected_keyframes_count=24,
        keyframes=[kf],
        mesh_glb_path="artifacts/video_recon/mesh.glb",
        execution_duration_seconds=45.2,
        memory_peak_mb=280.0,
    )
    dumped = res.model_dump_json()
    loaded = VideoReconstructionResult.model_validate_json(dumped)
    assert loaded.id == "vrec_001"
    assert loaded.status == ProcessingStatus.COMPLETED
    assert len(loaded.source_videos) == 1
    assert loaded.selected_keyframes_count == 24


def test_phase01e_hybrid_contracts():
    """Verify validation and serialization of Phase 01E Hybrid Reconstruction contracts."""
    align = HybridAlignmentMetrics(
        icp_residual_error=0.0042,
        scale_factor=1.85,
        rotation_matrix=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        translation_vector=[0.1, -0.05, 0.8],
        is_compatible=True,
    )
    assert align.icp_residual_error == 0.0042
    assert align.is_compatible is True

    comp = GeometryComparisonMetrics(
        before_vertex_count=5000,
        after_vertex_count=6500,
        before_face_count=9800,
        after_face_count=12800,
        surface_area_increase_pct=24.5,
        observed_surface_chamfer_error=0.0,
        completed_surface_area=0.35,
    )
    assert comp.before_face_count == 9800
    assert comp.after_face_count == 12800
    assert comp.observed_surface_chamfer_error == 0.0

    prov = ProvenanceBreakdown(
        percentage_evidence_observed=78.5,
        percentage_surface_interpolated=4.5,
        percentage_ai_estimated=17.0,
    )

    hybrid = HybridReconstructionResult(
        id="hyb_001",
        status=ProcessingStatus.COMPLETED,
        generative_prior_engine="triposr_v1",
        user_consent_granted=True,
        alignment_metrics=align,
        comparison_metrics=comp,
        provenance=prov,
        mesh_glb_path="artifacts/hybrid/mesh_hybrid.glb",
        mesh_obj_path="artifacts/hybrid/mesh_hybrid.obj",
        blend_path="artifacts/hybrid/mesh_hybrid.blend",
        provenance_render_path="artifacts/hybrid/provenance_render.png",
        execution_duration_seconds=38.4,
        memory_peak_mb=1250.0,
    )
    dumped = hybrid.model_dump_json()
    loaded = HybridReconstructionResult.model_validate_json(dumped)
    assert loaded.id == "hyb_001"
    assert loaded.status == ProcessingStatus.COMPLETED
    assert loaded.comparison_metrics.after_face_count == 12800
    assert loaded.provenance.percentage_ai_estimated == 17.0


def test_phase01f_geometry_and_material_contracts():
    """Verify Phase 01F mesh topology, multi-LOD, and PBR material contracts."""
    from packages.contracts.models import (
        MeshTopologyReport,
        LODLevelInfo,
        PBRMaterialSet,
        AssetOptimizationResult,
    )

    init_topo = MeshTopologyReport(
        is_watertight=False,
        is_manifold=False,
        non_manifold_edge_count=4,
        non_manifold_vertex_count=2,
        boundary_edge_count=18,
        hole_count=2,
        self_intersection_count=1,
        degenerate_face_count=3,
        euler_characteristic=0,
    )
    assert init_topo.is_watertight is False
    assert init_topo.hole_count == 2

    repaired_topo = MeshTopologyReport(
        is_watertight=True,
        is_manifold=True,
        non_manifold_edge_count=0,
        non_manifold_vertex_count=0,
        boundary_edge_count=0,
        hole_count=0,
        self_intersection_count=0,
        degenerate_face_count=0,
        euler_characteristic=2,
    )
    assert repaired_topo.is_watertight is True
    assert repaired_topo.is_manifold is True

    lods = [
        LODLevelInfo(
            lod_level=0,
            target_ratio=1.0,
            vertex_count=10000,
            face_count=20000,
            mesh_path="mesh_lod0.glb",
            geometric_error_chamfer=0.0,
        ),
        LODLevelInfo(
            lod_level=1,
            target_ratio=0.5,
            vertex_count=5000,
            face_count=10000,
            mesh_path="mesh_lod1.glb",
            geometric_error_chamfer=0.002,
        ),
    ]
    assert len(lods) == 2
    assert lods[1].face_count == 10000

    pbr = PBRMaterialSet(
        albedo_path="texture_albedo.png",
        normal_path="texture_normal.png",
        roughness_path="texture_roughness.png",
        metallic_path="texture_metallic.png",
        ambient_occlusion_path="texture_ao.png",
        provenance_map_path="provenance_mask.png",
        observed_texture_coverage_pct=82.5,
        estimated_texture_coverage_pct=17.5,
    )
    assert pbr.observed_texture_coverage_pct == 82.5
    assert pbr.estimated_texture_coverage_pct == 17.5

    result = AssetOptimizationResult(
        id="opt_001",
        status=ProcessingStatus.COMPLETED,
        input_mesh_path="input_mesh.glb",
        initial_topology=init_topo,
        repaired_topology=repaired_topo,
        lods=lods,
        pbr_materials=pbr,
        excessive_ai_completion_flagged=False,
        blend_path="optimized.blend",
        preview_render_path="preview.png",
        execution_duration_seconds=12.4,
        memory_peak_mb=850.0,
    )
    dumped = result.model_dump_json()
    loaded = AssetOptimizationResult.model_validate_json(dumped)
    assert loaded.id == "opt_001"
    assert loaded.status == ProcessingStatus.COMPLETED
    assert loaded.initial_topology.is_watertight is False
    assert loaded.repaired_topology.is_watertight is True
    assert len(loaded.lods) == 2


def test_phase01g_accuracy_benchmark_contracts():
    """Verify Phase 01G accuracy metrics and benchmark report contracts."""
    from packages.contracts.models import (
        AccuracyMetricSet,
        PhotometricMetricSet,
        ReconstructionModeBenchmarkResult,
        AccuracyBenchmarkReport,
    )

    acc = AccuracyMetricSet(
        symmetric_chamfer_distance=0.0125,
        hausdorff_distance_95=0.0248,
        precision_tau={"1mm": 88.5, "2mm": 96.2, "5mm": 99.1},
        recall_completeness_tau={"1mm": 84.1, "2mm": 94.8, "5mm": 98.7},
        f_score_tau={"1mm": 86.2, "2mm": 95.5, "5mm": 98.9},
        dimensional_error_x=0.15,
        dimensional_error_y=0.22,
        dimensional_error_z=0.18,
        dimensional_error_diag_pct=1.12,
    )
    assert acc.symmetric_chamfer_distance == 0.0125
    assert acc.f_score_tau["1mm"] == 86.2

    photo = PhotometricMetricSet(
        silhouette_iou=0.912,
        psnr=28.45,
        ssim=0.884,
        texture_coverage_pct=92.4,
    )
    assert photo.psnr == 28.45

    res = ReconstructionModeBenchmarkResult(
        mode="multiview_photogrammetry",
        dataset_name="real_dice_iphone",
        ground_truth_source="calibrated_dice_cad",
        vertex_count=6500,
        face_count=12000,
        geometric_accuracy=acc,
        photometric_fidelity=photo,
        observed_chamfer=0.0125,
        ai_estimated_chamfer=0.0,
        execution_time_seconds=42.5,
        peak_ram_mb=1850.0,
        device_used="cpu",
        blender_verified=True,
    )
    assert res.mode == "multiview_photogrammetry"
    assert res.geometric_accuracy.symmetric_chamfer_distance == 0.0125

    report = AccuracyBenchmarkReport(
        id="bench_001",
        status=ProcessingStatus.COMPLETED,
        results=[res],
        failure_cases=[{"case": "unsuitable_blurred", "reason": "motion_blur"}],
        summary_tables={"mean_chamfer": 0.0125},
        execution_duration_seconds=125.0,
        memory_peak_mb=2100.0,
    )
    dumped = report.model_dump_json()
    loaded = AccuracyBenchmarkReport.model_validate_json(dumped)
    assert loaded.id == "bench_001"
    assert loaded.status == ProcessingStatus.COMPLETED
    assert len(loaded.results) == 1
    assert loaded.results[0].dataset_name == "real_dice_iphone"



