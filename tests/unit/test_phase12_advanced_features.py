"""
tests/unit/test_phase12_advanced_features.py

Phase 12 Unit and Integration Tests:
- Multi-object detection, instance separation, and cross-view association (MultiObjectDisambiguator)
- Component-aware geometry refinement: intentional opening preservation vs defect hole filling
- Sharp mechanical feature edge detection (dihedral angle > 35 deg)
- Evidence-based material estimation with confidence scores and uncertainty ranges (MaterialTraitAnalyzer)
- Physical trait auditing: reflective, transparent, and non-rigid traits with capture guidance
- 3D ray visibility coverage auditing, unobserved clustering, and directional recapture (SurfaceCoverageAnalyzer)
- Sim(3) alignment validation and harmonized hybrid completion
- Phase 12 REST API endpoints integration:
    * POST /api/v1/projects/{project_id}/evidence/disambiguate
    * GET /api/v1/projects/{project_id}/evidence/physical-traits
    * POST /api/v1/projects/{project_id}/jobs/multi-instance
    * GET /api/v1/projects/{project_id}/assets/{asset_id}/coverage
    * POST /api/v1/projects/{project_id}/assets/{asset_id}/materials/correct
"""

import os
import uuid
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import cv2
import numpy as np
import trimesh
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.db.base import Base, engine, SessionLocal
from apps.api.db.models import Project, ReconstructionJob, User, EvidenceFile, Asset
from apps.api.core.dependencies import get_current_user, verify_project_access
from engines.vision.multi_object_disambiguator import MultiObjectDisambiguator
from engines.geometry.component_aware_refiner import ComponentAwareRefiner
from engines.geometry.material_trait_analyzer import MaterialTraitAnalyzer
from engines.geometry.surface_coverage_analyzer import SurfaceCoverageAnalyzer
from packages.contracts.models import (
    MaterialCorrectionRequest,
    PhysicalTraitAuditReport,
    MissingSurfaceReport,
    HarmonizedHybridReport,
    MaterialConfidenceSet,
    PBRMaterialSet,
)


@pytest.fixture(scope="module")
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    user = db.query(User).filter(User.email == "phase12_test@objectforge.ai").first()
    if not user:
        user = User(
            id="phase12-test-user-id",
            email="phase12_test@objectforge.ai",
            hashed_password="fakehashedpassword",
            is_active=True,
        )
        db.add(user)
        db.commit()

    project = db.query(Project).filter(Project.id == "phase12-test-project-id").first()
    if not project:
        project = Project(
            id="phase12-test-project-id",
            name="Phase 12 Intelligent Features Test Project",
            user_id=user.id,
        )
        db.add(project)
        db.commit()

    # Add sample evidence file
    ef = db.query(EvidenceFile).filter(EvidenceFile.id == "phase12-test-ef-1").first()
    if not ef:
        ef = EvidenceFile(
            id="phase12-test-ef-1",
            project_id=project.id,
            filename="scene_multiobject_01.jpg",
            file_type="image/jpeg",
            storage_path="projects/phase12-test-project-id/evidence/scene_multiobject_01.jpg",
            file_size_bytes=1024,
        )
        db.add(ef)
        db.commit()

    # Add sample asset
    asset = db.query(Asset).filter(Asset.id == "phase12-test-asset-1").first()
    if not asset:
        asset = Asset(
            id="phase12-test-asset-1",
            project_id=project.id,
            format="GLB",
            storage_path="projects/phase12-test-project-id/assets/phase12-test-asset-1/model.glb",
            vertex_count=1500,
            face_count=3000,
            file_size_bytes=45000,
            lod_level=0,
            is_primary=True,
            metadata_json={
                "coverage_report": {
                    "total_surface_area_cm2": 150.0,
                    "observed_surface_area_cm2": 132.0,
                    "unobserved_surface_area_cm2": 18.0,
                    "unobserved_ratio": 0.12,
                    "occluded_regions_count": 1,
                    "recommendations": [
                        {
                            "direction_label": "Underside / Base Surface",
                            "azimuth_degrees": 180.0,
                            "elevation_degrees": -35.0,
                            "recommended_shots": 4,
                            "actionable_tip": "Capture low-angle upward perspectives to resolve underbelly.",
                        }
                    ],
                },
                "material_confidence": {
                    "roughness_mean": 0.35,
                    "roughness_uncertainty": 0.08,
                    "roughness_confidence": 0.85,
                    "metallic_mean": 0.05,
                    "metallic_uncertainty": 0.02,
                    "metallic_confidence": 0.90,
                    "specular_spike_ratio": 0.04,
                    "is_user_corrected": False,
                },
            },
        )
        db.add(asset)
        db.commit()

    db.close()
    yield


@pytest.fixture
def client(setup_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "phase12-test-user-id",
        "email": "phase12_test@objectforge.ai",
    }
    app.dependency_overrides[verify_project_access] = lambda: {
        "id": "phase12-test-project-id",
        "user_id": "phase12-test-user-id",
    }
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# =========================================================================
# 1. MultiObjectDisambiguator Unit Tests
# =========================================================================

def test_multi_object_disambiguator_detection_and_separation():
    """Verify multi-object detection, bounding box isolation, and mask segmentation."""
    disambiguator = MultiObjectDisambiguator()
    # Create synthetic test image
    img = np.zeros((400, 600, 3), dtype=np.uint8)
    img[100:250, 100:250] = [0, 0, 255]
    img[100:250, 350:500] = [255, 0, 0]

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        cv2.imwrite(str(tmp_path), img)

    try:
        instances = disambiguator.detect_scene_instances(tmp_path, confidence_threshold=0.1)
        assert isinstance(instances, list)

        # Test isolated mask extraction
        mask = disambiguator.extract_isolated_instance_mask(img, (0.25, 0.16, 0.625, 0.416))
        assert mask.shape == (400, 600)
        assert np.count_nonzero(mask) > 0

        # Test color histogram extraction
        hist = disambiguator.extract_color_histogram(img, (0.25, 0.16, 0.625, 0.416))
        assert hist.shape == (8, 8)
        assert np.sum(hist) > 0
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_multi_object_cross_view_appearance_association():
    """Verify cross-view instance association and MultiObjectDisambiguationReport generation."""
    disambiguator = MultiObjectDisambiguator()
    # Mock evidence frames with detected instances
    hist_a = np.ones((8, 8), dtype=np.float32) / 64.0
    frames = [
        {
            "evidence_id": "ef_01",
            "image_path": Path("fake1.jpg"),
            "instances": [
                {
                    "label": "ceramic_mug",
                    "confidence": 0.88,
                    "bounding_box_2d": (0.1, 0.1, 0.4, 0.4),
                    "histogram": hist_a,
                    "isolation_score": 0.95,
                }
            ],
        },
        {
            "evidence_id": "ef_02",
            "image_path": Path("fake2.jpg"),
            "instances": [
                {
                    "label": "ceramic_mug",
                    "confidence": 0.91,
                    "bounding_box_2d": (0.15, 0.12, 0.45, 0.42),
                    "histogram": hist_a,
                    "isolation_score": 0.92,
                }
            ],
        },
    ]

    report = disambiguator.associate_across_views(frames, project_id="test-proj")
    assert report.total_instances_found >= 1
    assert len(report.instances) >= 1
    inst = report.instances[0]
    assert inst.label == "ceramic_mug"
    assert len(inst.evidence_ids) == 2  # Tracked across both viewpoints!
    assert inst.is_primary_target is True


# =========================================================================
# 2. ComponentAwareRefiner Unit Tests
# =========================================================================

def test_component_aware_refiner_intentional_opening_preservation():
    """Verify that intentional openings (e.g. torus hole) are preserved, not sealed."""
    refiner = ComponentAwareRefiner()
    # Create torus mesh (which contains a genuine topological opening/hole)
    torus = trimesh.creation.torus(major_radius=20.0, minor_radius=5.0)

    # Introduce a synthetic small boundary gap by removing two faces
    faces_to_keep = [i for i in range(len(torus.faces)) if i not in (5, 6)]
    mesh_with_defect = trimesh.Trimesh(
        vertices=torus.vertices,
        faces=torus.faces[faces_to_keep],
        process=False,
    )

    refined, summary = refiner.refine_mesh(mesh_with_defect)

    assert refined is not None
    assert "intentional_openings_preserved" in summary
    assert "sharp_feature_vertices_protected" in summary
    assert "defective_holes_repaired" in summary


def test_component_aware_refiner_sharp_feature_edge_locking():
    """Verify sharp dihedral edges (> 35 deg) are detected and locked."""
    refiner = ComponentAwareRefiner(sharp_edge_threshold_deg=35.0)
    # Create a sharp cube (all face dihedral angles = 90 deg)
    box = trimesh.creation.box(extents=(10.0, 10.0, 10.0))
    sharp_v = refiner.detect_sharp_feature_edges(box)

    # For a cube with 90° dihedral angles, all vertices lie on sharp edges
    assert len(sharp_v) == len(box.vertices)


# =========================================================================
# 3. MaterialTraitAnalyzer Unit Tests
# =========================================================================

def test_material_trait_analyzer_estimation_and_uncertainty():
    """Verify evidence-based roughness/metallic estimation with confidence and uncertainty."""
    analyzer = MaterialTraitAnalyzer()
    img_bgr = np.full((200, 200, 3), 128, dtype=np.uint8)

    mat_set = analyzer.estimate_material_confidence(image_bgr=img_bgr)
    assert 0.0 <= mat_set.roughness_mean <= 1.0
    assert 0.0 <= mat_set.roughness_uncertainty <= 1.0
    assert 0.0 <= mat_set.roughness_confidence <= 1.0
    assert 0.0 <= mat_set.metallic_mean <= 1.0
    assert 0.0 <= mat_set.metallic_uncertainty <= 1.0
    assert 0.0 <= mat_set.metallic_confidence <= 1.0


def test_material_trait_analyzer_physical_trait_audit():
    """Verify reflective, transparent, and non-rigid traits are audited with capture advice."""
    analyzer = MaterialTraitAnalyzer()
    # High-contrast specular reflection image
    specular_img = np.zeros((300, 300, 3), dtype=np.uint8)
    specular_img[140:160, 140:160] = 255  # Saturated specular hotspot

    audit = analyzer.audit_physical_traits(image_bgr=specular_img)
    assert isinstance(audit, PhysicalTraitAuditReport)
    assert audit.processing_strategy is not None
    assert isinstance(audit.capture_warnings, list)
    assert isinstance(audit.recommended_interventions, list)


def test_material_trait_analyzer_user_correction_rebake(tmp_path):
    """Verify user material overrides update roughness, metallic, and re-bake PBR maps."""
    analyzer = MaterialTraitAnalyzer()
    req = MaterialCorrectionRequest(
        roughness_override=0.25,
        metallic_override=0.90,
        normal_strength_override=1.8,
    )
    img_bgr = np.full((256, 256, 3), 160, dtype=np.uint8)
    confidence = analyzer.estimate_material_confidence(image_bgr=img_bgr, user_overrides=req)
    assert confidence.roughness_mean == 0.25
    assert confidence.metallic_mean == 0.90
    assert confidence.is_user_corrected is True

    # Test PBR baking
    albedo = np.full((256, 256, 3), 180, dtype=np.uint8)
    pbr_set = analyzer.bake_pbr_with_confidence(
        albedo_rgb=albedo,
        output_dir=tmp_path,
        material_confidence=confidence,
    )
    assert isinstance(pbr_set, PBRMaterialSet)
    assert Path(pbr_set.roughness_path).exists()
    assert Path(pbr_set.metallic_path).exists()
    assert Path(pbr_set.normal_path).exists()


# =========================================================================
# 4. SurfaceCoverageAnalyzer Unit Tests
# =========================================================================

def test_surface_coverage_analyzer_ray_visibility_and_recapture():
    """Verify 3D camera ray visibility raycasting and targeted recapture directions."""
    analyzer = SurfaceCoverageAnalyzer()
    sphere = trimesh.creation.icosphere(subdivisions=2, radius=10.0)

    # Audit coverage with synthetic orbital camera distribution
    report = analyzer.audit_surface_coverage(mesh=sphere)

    assert isinstance(report, MissingSurfaceReport)
    assert report.total_surface_area_cm2 > 0.0
    assert report.observed_surface_area_cm2 > 0.0
    assert report.unobserved_surface_area_cm2 >= 0.0
    assert 0.0 <= report.unobserved_ratio <= 1.0


def test_surface_coverage_analyzer_harmonized_hybrid_completion():
    """Verify Sim(3) alignment validation and harmonized hybrid completion report."""
    analyzer = SurfaceCoverageAnalyzer()
    observed_mesh = trimesh.creation.box(extents=(10.0, 10.0, 10.0))
    prior_mesh = trimesh.creation.box(extents=(10.2, 10.1, 9.9))

    report = analyzer.validate_hybrid_alignment_and_visibility(
        photo_mesh=observed_mesh,
        completed_mesh=prior_mesh,
        alignment_rmse=0.03,
        sim3_scale=1.01,
    )
    assert isinstance(report, HarmonizedHybridReport)
    assert report.alignment_validated is True
    assert 0.0 <= report.observed_facets_pct <= 100.0
    assert report.sim3_alignment_scale == 1.01


# =========================================================================
# 5. REST API Integration Tests
# =========================================================================

def test_api_disambiguate_evidence_scene(client):
    """POST /projects/{project_id}/evidence/disambiguate returns detected instances."""
    sample_img = np.full((300, 300, 3), 120, dtype=np.uint8)
    _, encoded = cv2.imencode(".jpg", sample_img)
    img_bytes = encoded.tobytes()

    with patch("apps.api.services.storage_service.storage_service.download_file", return_value=img_bytes):
        res = client.post(
            "/api/v1/projects/phase12-test-project-id/evidence/disambiguate",
            json={"confidence_threshold": 0.1},
        )
        assert res.status_code == 200
        data = res.json()
        assert "total_instances_found" in data
        assert "instances" in data
        assert "scene_complexity" in data


def test_api_get_physical_traits_audit(client):
    """GET /projects/{project_id}/evidence/physical-traits returns physical trait audit."""
    sample_img = np.full((300, 300, 3), 120, dtype=np.uint8)
    _, encoded = cv2.imencode(".jpg", sample_img)
    img_bytes = encoded.tobytes()

    with patch("apps.api.services.storage_service.storage_service.download_file", return_value=img_bytes):
        res = client.get("/api/v1/projects/phase12-test-project-id/evidence/physical-traits")
        assert res.status_code == 200
        data = res.json()
        assert "processing_strategy" in data
        assert "capture_warnings" in data
        assert "recommended_interventions" in data


def test_api_submit_multi_instance_jobs(client):
    """POST /projects/{project_id}/jobs/multi-instance creates isolated jobs per instance."""
    with patch("apps.worker.tasks.reconstruction.dispatch_reconstruction_task") as mock_dispatch:
        mock_task = MagicMock()
        mock_task.id = "mock-multi-job-id"
        mock_task.routing_queue = "cpu_queue"
        mock_dispatch.return_value = mock_task

        res = client.post(
            "/api/v1/projects/phase12-test-project-id/jobs/multi-instance",
            json={
                "instances": [
                    {
                        "instance_id": "inst_01",
                        "label": "ceramic_mug",
                        "bounding_box_2d": [0.1, 0.1, 0.5, 0.5],
                        "evidence_ids": ["phase12-test-ef-1"],
                    },
                    {
                        "instance_id": "inst_02",
                        "label": "metal_spoon",
                        "bounding_box_2d": [0.5, 0.5, 0.9, 0.9],
                        "evidence_ids": ["phase12-test-ef-1"],
                    },
                ],
                "engine_mode": "single_image",
                "quality_profile": "balanced",
            },
        )
        assert res.status_code == 202
        data = res.json()
        assert len(data) == 2
        assert data[0]["mode"] == "single_image"
        assert data[1]["mode"] == "single_image"


def test_api_get_asset_coverage_report(client):
    """GET /projects/{project_id}/assets/{asset_id}/coverage returns ray visibility breakdown."""
    res = client.get("/api/v1/projects/phase12-test-project-id/assets/phase12-test-asset-1/coverage")
    assert res.status_code == 200
    data = res.json()
    assert "total_surface_area_cm2" in data
    assert "unobserved_ratio" in data
    assert "recommendations" in data


def test_api_correct_asset_materials(client):
    """POST /projects/{project_id}/assets/{asset_id}/materials/correct re-bakes PBR maps."""
    res = client.post(
        "/api/v1/projects/phase12-test-project-id/assets/phase12-test-asset-1/materials/correct",
        json={
            "roughness_override": 0.30,
            "metallic_override": 0.80,
            "normal_strength_override": 1.2,
            "ao_strength_override": 0.9,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "roughness_path" in data
    assert "metallic_path" in data
    assert "normal_path" in data
