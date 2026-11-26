"""
tests/unit/test_evidence_analysis.py

Unit tests for Phase 01C.4 Intelligent Evidence Quality Analyzer and Capture Guidance.
Verifies ingestion validation, sharpness/exposure quality metrics, duplicate detection,
RANSAC geometric verification, graph clustering, guidance generation, and readiness assessment.
"""

from pathlib import Path
import cv2
import numpy as np
import pytest

from packages.contracts.enums import (
    CaptureQualityProfile,
    ObjectCategory,
    MaterialType,
    ReadinessStatus,
    ReconstructionReadinessMode,
    QualityRating,
    InputModality,
)
from packages.contracts.models import (
    EvidenceItem,
    EvidenceCollection,
    EvidenceIngestionReport,
    EvidenceQualityReport,
)
from packages.contracts.interfaces import EvidenceAnalyzer
from engines.evidence.ingestion import EvidenceIngestor
from engines.evidence.quality_analyzer import EvidenceQualityAnalyzer
from engines.evidence.multi_image import MultiImageAnalyzer
from engines.evidence.guidance_engine import IntelligentGuidanceEngine, COVERAGE_GUIDELINE_DISCLAIMER
from engines.evidence.readiness_assessor import ReadinessAssessor


# -----------------------------------------------------------------------------
# Test Fixtures
# -----------------------------------------------------------------------------

@pytest.fixture
def synthetic_pattern_image():
    """Create a high-contrast textured pattern image (checkerboard + circles)."""
    img = np.zeros((256, 256, 3), dtype=np.uint8)
    for i in range(0, 256, 32):
        for j in range(0, 256, 32):
            if (i // 32 + j // 32) % 2 == 0:
                img[i:i+32, j:j+32] = 200
    cv2.circle(img, (128, 128), 50, (30, 220, 30), -1)
    cv2.rectangle(img, (40, 40), (90, 90), (220, 40, 40), -1)
    return img


# -----------------------------------------------------------------------------
# 1. Ingestion Subsystem Unit Tests
# -----------------------------------------------------------------------------

def test_ingestor_valid_and_corrupt_files(tmp_path, synthetic_pattern_image):
    ingestor = EvidenceIngestor(min_image_dim=32, max_image_dim=4096)

    # 1. Valid image
    valid_p = tmp_path / "valid.jpg"
    cv2.imwrite(str(valid_p), synthetic_pattern_image)
    rep_valid = ingestor.validate_file(valid_p)
    assert rep_valid.is_valid is True
    assert rep_valid.is_corrupted is False
    assert rep_valid.width == 256
    assert rep_valid.height == 256
    assert rep_valid.channels == 3

    # 2. Corrupt / truncated image
    corrupt_p = tmp_path / "corrupt.jpg"
    corrupt_p.write_bytes(b"NOT_A_VALID_JPEG_HEADER_RANDOM_TRUNCATED_GARBAGE")
    rep_corrupt = ingestor.validate_file(corrupt_p)
    assert rep_corrupt.is_valid is False
    assert rep_corrupt.is_corrupted is True
    assert len(rep_corrupt.warnings) > 0

    # 3. Empty file (0 bytes)
    empty_p = tmp_path / "empty.png"
    empty_p.write_bytes(b"")
    rep_empty = ingestor.validate_file(empty_p)
    assert rep_empty.is_valid is False
    assert rep_empty.is_corrupted is True

    # 4. Non-existent file
    missing_p = tmp_path / "does_not_exist.jpg"
    rep_missing = ingestor.validate_file(missing_p)
    assert rep_missing.is_valid is False
    assert rep_missing.is_corrupted is True

    # 5. Batch directory ingestion
    rep_dir = ingestor.ingest_directory(tmp_path)
    assert rep_dir.total_files_inspected >= 3
    assert rep_dir.valid_files_count == 1
    assert rep_dir.corrupted_files_count >= 2


# -----------------------------------------------------------------------------
# 2. Quality Analyzer Unit Tests
# -----------------------------------------------------------------------------

def test_quality_analyzer_sharpness_and_exposure_metrics(synthetic_pattern_image):
    analyzer = EvidenceQualityAnalyzer()

    # 1. Sharp clean image
    q_sharp = analyzer.analyze_image_array(synthetic_pattern_image, evidence_id="sharp_01")
    assert q_sharp.sharpness_score > 0.40
    assert q_sharp.has_motion_blur is False
    assert q_sharp.reconstruction_feasibility > 0.40

    # 2. Artificially blurred image
    blurred = cv2.GaussianBlur(synthetic_pattern_image, (35, 35), 10.0)
    q_blur = analyzer.analyze_image_array(blurred, evidence_id="blur_01")
    assert q_blur.has_motion_blur is True
    assert q_blur.sharpness_score < q_sharp.sharpness_score
    assert any("blur" in iss.lower() for iss in q_blur.issues)

    # 3. Severely underexposed image (crushed shadows)
    underexposed = (synthetic_pattern_image.astype(np.float32) * 0.02).astype(np.uint8)
    q_under = analyzer.analyze_image_array(underexposed, evidence_id="under_01")
    assert q_under.has_underexposure is True
    assert q_under.shadow_clipping_ratio > 0.50

    # 4. Severely overexposed image (blown highlights)
    overexposed = np.clip(synthetic_pattern_image.astype(np.float32) + 230, 0, 255).astype(np.uint8)
    q_over = analyzer.analyze_image_array(overexposed, evidence_id="over_01")
    assert q_over.has_overexposure is True
    assert q_over.highlight_clipping_ratio > 0.50


def test_quality_analyzer_contract_interface(tmp_path, synthetic_pattern_image):
    analyzer = EvidenceQualityAnalyzer()
    assert isinstance(analyzer, EvidenceAnalyzer)

    img_path = tmp_path / "test_item.png"
    cv2.imwrite(str(img_path), synthetic_pattern_image)

    item = EvidenceItem(
        id="ev_test_1",
        uri=str(img_path),
        filename="test_item.png",
        modality=InputModality.SINGLE_IMAGE,
        format="png",
        width=256,
        height=256,
        file_size_bytes=img_path.stat().st_size,
        checksum_sha256="test_sha",
    )
    collection = EvidenceCollection(id="coll_1", project_id="proj_001", items=[item])

    rep_item = analyzer.analyze_item(item)
    assert isinstance(rep_item, EvidenceQualityReport)
    assert rep_item.evidence_id == "ev_test_1"

    rep_coll = analyzer.analyze_collection(collection)
    assert len(rep_coll) == 1
    assert rep_coll[0].evidence_id == "ev_test_1"


# -----------------------------------------------------------------------------
# 3. Multi-Image Duplicate & RANSAC Matching Unit Tests
# -----------------------------------------------------------------------------

def test_exact_and_near_duplicate_detection(tmp_path, synthetic_pattern_image):
    analyzer = MultiImageAnalyzer()

    # Image A
    p_a = tmp_path / "img_a.png"
    cv2.imwrite(str(p_a), synthetic_pattern_image)

    # Image B: Exact duplicate
    p_b = tmp_path / "img_b.png"
    cv2.imwrite(str(p_b), synthetic_pattern_image)

    # Image C: Near duplicate (slightly tweaked pixel values)
    slightly_tweaked = synthetic_pattern_image.copy()
    slightly_tweaked[0, 0] = (slightly_tweaked[0, 0] + 5) % 255
    p_c = tmp_path / "img_c.png"
    cv2.imwrite(str(p_c), slightly_tweaked)

    # Image D: Completely different image
    inverted = 255 - synthetic_pattern_image
    p_d = tmp_path / "img_d.png"
    cv2.imwrite(str(p_d), inverted)

    exact_groups, near_pairs = analyzer.find_duplicates([p_a, p_b, p_c, p_d])

    # Exactly p_a and p_b should form an exact duplicate group
    assert len(exact_groups) >= 1
    flat_exact = [Path(p).name for p in exact_groups[0]]
    assert "img_a.png" in flat_exact and "img_b.png" in flat_exact

    # Near duplicate should find pairs between a, b, and c
    assert len(near_pairs) >= 1


def test_geometric_ransac_feature_matching(synthetic_pattern_image):
    analyzer = MultiImageAnalyzer(min_inlier_matches=10, min_inlier_ratio=0.15)

    gray1 = cv2.cvtColor(synthetic_pattern_image, cv2.COLOR_BGR2GRAY)
    # Transform: 10px translation
    M = np.float32([[1, 0, 10], [0, 1, 5]])
    gray2 = cv2.warpAffine(gray1, M, (256, 256))

    kps1, descs1 = analyzer.extract_features(gray1)
    kps2, descs2 = analyzer.extract_features(gray2)

    assert len(kps1) > 15
    assert len(kps2) > 15

    match = analyzer.match_pair("frame_1", kps1, descs1, "frame_2", kps2, descs2)
    assert match.raw_matches_count >= 10
    assert match.inlier_matches_count >= 8
    assert match.inlier_ratio > 0.30
    assert match.geometric_verification_model == "fundamental_matrix_ransac"


def test_connectivity_graph_clustering():
    analyzer = MultiImageAnalyzer()
    from packages.contracts.models import PairwiseMatch

    image_ids = ["img_1", "img_2", "img_3", "img_4", "img_isolated"]
    # Cluster 1: img_1, img_2, img_3 connected in a triangle
    # Cluster 2: img_4 is not connected to Cluster 1
    # img_isolated: 0 edges
    matches = [
        PairwiseMatch(image_a_id="img_1", image_b_id="img_2", raw_matches_count=50, inlier_matches_count=35, inlier_ratio=0.7, is_connected=True),
        PairwiseMatch(image_a_id="img_2", image_b_id="img_3", raw_matches_count=40, inlier_matches_count=30, inlier_ratio=0.75, is_connected=True),
        PairwiseMatch(image_a_id="img_1", image_b_id="img_3", raw_matches_count=30, inlier_matches_count=20, inlier_ratio=0.66, is_connected=True),
        PairwiseMatch(image_a_id="img_3", image_b_id="img_4", raw_matches_count=10, inlier_matches_count=2, inlier_ratio=0.2, is_connected=False),
    ]

    graph_rep = analyzer.build_connectivity_graph(image_ids, matches)
    assert graph_rep.total_images == 5
    assert graph_rep.connected_pairs_count == 3
    assert graph_rep.largest_component_size == 3
    assert "img_isolated" in graph_rep.isolated_image_ids
    assert graph_rep.has_multiple_clusters is True


# -----------------------------------------------------------------------------
# 4. Guidance Engine Unit Tests
# -----------------------------------------------------------------------------

def test_guidance_engine_profiles_and_object_directives():
    engine = IntelligentGuidanceEngine()

    # 1. Quick profile
    rep_quick = engine.generate_guidance_report(
        profile=CaptureQualityProfile.QUICK,
        target_object_label="Tactical Flashlight",
        detected_category=ObjectCategory.TOOLS,
        material_type=MaterialType.METALLIC_POLISHED,
        has_thin_components=True,
        has_internal_cavities=True,
    )
    assert rep_quick.recommended_min_photos >= 16
    assert rep_quick.recommended_elevation_rings == 1
    assert COVERAGE_GUIDELINE_DISCLAIMER in rep_quick.coverage_guideline_disclaimer
    assert any("polariz" in m.lower() for m in rep_quick.material_advice)
    assert any("thin" in t.lower() or "depth" in t.lower() for t in rep_quick.thin_component_advice)
    assert any("cavities" in c.lower() or "aperture" in c.lower() for c in rep_quick.aperture_cavity_advice)

    # 2. Professional profile
    rep_pro = engine.generate_guidance_report(
        profile=CaptureQualityProfile.PROFESSIONAL,
        target_object_label="Mechanical Gearbox",
        detected_category=ObjectCategory.INDUSTRIAL_PARTS,
        material_type=MaterialType.METALLIC_BRUSHED,
    )
    assert rep_pro.recommended_min_photos >= 60
    assert rep_pro.recommended_elevation_rings == 3
    assert len(rep_pro.recommendations) >= 5


# -----------------------------------------------------------------------------
# 5. Readiness Assessor Unit Tests
# -----------------------------------------------------------------------------

def test_readiness_assessor_decision_matrix():
    assessor = ReadinessAssessor()
    from packages.contracts.models import (
        EvidenceIngestionItemReport,
        ConnectivityGraphReport,
        ConnectivityCluster,
        MultiImageAnalysisReport,
        LightingConsistencyReport,
    )

    # Case 1: 0 valid files -> INSUFFICIENT_EVIDENCE
    ing_empty = EvidenceIngestionReport(
        total_files_inspected=2,
        valid_files_count=0,
        corrupted_files_count=2,
        rejected_files_count=0,
        items=[],
    )
    r_empty = assessor.assess_readiness(ing_empty, [])
    assert r_empty.readiness_status == ReadinessStatus.INSUFFICIENT_EVIDENCE
    assert r_empty.recommended_mode == ReconstructionReadinessMode.UNSUPPORTED
    assert len(r_empty.blockers) > 0

    # Case 2: Exactly 1 valid file -> APPROXIMATE_GENERATION_ONLY (SINGLE_VIEW_NEURAL)
    ing_single = EvidenceIngestionReport(
        total_files_inspected=1,
        valid_files_count=1,
        corrupted_files_count=0,
        rejected_files_count=0,
        items=[
            EvidenceIngestionItemReport(
                evidence_id="ev_01",
                file_path="chair.png",
                is_valid=True,
                file_format="png",
                file_size_bytes=1000,
                width=512,
                height=512,
                channels=3,
            )
        ],
    )
    q_single = [
        EvidenceQualityReport(
            evidence_id="ev_01",
            is_valid_format=True,
            resolution_width=512,
            resolution_height=512,
            sharpness_score=0.8,
            exposure_score=0.8,
            contrast_score=0.8,
            has_motion_blur=False,
            has_underexposure=False,
            has_overexposure=False,
            shadow_clipping_ratio=0.01,
            highlight_clipping_ratio=0.01,
            foreground_occupancy_ratio=0.5,
            quality_rating=QualityRating.GOOD,
            reconstruction_feasibility=0.8,
        )
    ]
    r_single = assessor.assess_readiness(ing_single, q_single)
    assert r_single.readiness_status == ReadinessStatus.APPROXIMATE_GENERATION_ONLY
    assert r_single.recommended_mode == ReconstructionReadinessMode.SINGLE_VIEW_NEURAL
    assert r_single.is_single_view_feasible is True
    assert r_single.is_photogrammetry_feasible is False

    # Case 3: Connected multi-view collection (20 images, dense graph) -> READY_FOR_RECONSTRUCTION
    ing_multi = EvidenceIngestionReport(
        total_files_inspected=20,
        valid_files_count=20,
        corrupted_files_count=0,
        rejected_files_count=0,
    )
    c0 = ConnectivityCluster(cluster_id=0, image_ids=[f"img_{i}" for i in range(20)], is_largest_component=True)
    g_dense = ConnectivityGraphReport(
        total_images=20,
        connected_pairs_count=45,
        covisibility_density=0.24,
        clusters=[c0],
        largest_component_size=20,
        isolated_image_ids=[],
        has_multiple_clusters=False,
    )
    m_dense = MultiImageAnalysisReport(
        total_images=20,
        connectivity_graph=g_dense,
    )
    r_multi = assessor.assess_readiness(ing_multi, [], multi_image_report=m_dense)
    assert r_multi.readiness_status == ReadinessStatus.READY_FOR_RECONSTRUCTION
    assert r_multi.recommended_mode == ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY
    assert r_multi.is_photogrammetry_feasible is True
    assert r_multi.estimated_photogrammetry_registration_rate > 0.80
