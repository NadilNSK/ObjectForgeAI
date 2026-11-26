"""
tests/unit/test_topology_and_lods.py

Unit tests for ObjectForge AI Phase 01F:
Topology auditing, non-manifold edge detection, controlled hole filling,
multi-LOD decimation, and PBR material estimation.
"""

import sys
from pathlib import Path
import pytest
import numpy as np
import trimesh

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engines.geometry.topology_repairer import TopologyRepairer
from engines.geometry.lod_generator import LODGenerator
from engines.geometry.pbr_estimator import PBREstimator


def test_topology_audit_pristine_box():
    """Verify TopologyRepairer correctly audits a closed watertight box."""
    repairer = TopologyRepairer()
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))

    report = repairer.audit_topology(box)
    assert report.is_watertight is True
    assert report.is_manifold is True
    assert report.non_manifold_edge_count == 0
    assert report.boundary_edge_count == 0
    assert report.hole_count == 0
    assert report.degenerate_face_count == 0
    assert report.euler_characteristic == 2


def test_topology_repair_punctured_box():
    """Verify TopologyRepairer closes small boundary loops and restores watertightness."""
    repairer = TopologyRepairer(max_hole_vertices=10, fill_controlled_holes=True)
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    # Remove one quad face (faces 0 and 1)
    box.update_faces([i for i in range(len(box.faces)) if i not in (0, 1)])

    pre_audit = repairer.audit_topology(box)
    assert pre_audit.is_watertight is False
    assert pre_audit.boundary_edge_count == 4
    assert pre_audit.hole_count == 1

    repaired, post_audit = repairer.repair_topology(box)
    assert post_audit.is_watertight is True
    assert post_audit.hole_count == 0
    assert post_audit.boundary_edge_count == 0


def test_topology_repair_preserves_large_openings():
    """Verify TopologyRepairer preserves large boundary loops (intentional functional openings)."""
    # max_hole_vertices=4 means holes with > 4 vertices are preserved
    repairer = TopologyRepairer(max_hole_vertices=4, fill_controlled_holes=True)
    cylinder = trimesh.creation.cylinder(radius=1.0, height=2.0, sections=16)
    # Cylinder has open ends if cap is omitted, or let's create a cylinder without caps
    # Remove top cap faces
    top_faces = [i for i, n in enumerate(cylinder.face_normals) if n[2] > 0.9]
    cylinder.update_faces([i for i in range(len(cylinder.faces)) if i not in top_faces])

    pre_audit = repairer.audit_topology(cylinder)
    assert pre_audit.hole_count >= 1

    # Repair should NOT close the 16-vertex cylinder mouth
    repaired, post_audit = repairer.repair_topology(cylinder)
    assert post_audit.boundary_edge_count > 0  # Preserved open mouth!


def test_lod_generation_hierarchy(tmp_path):
    """Verify LODGenerator produces multi-level LOD hierarchy with decreasing polygon counts."""
    lod_gen = LODGenerator(lod_ratios=[1.0, 0.75, 0.50, 0.25])
    # Create an icosphere with sufficient subdivision
    sphere = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    assert len(sphere.faces) == 1280

    lods = lod_gen.generate_lods(sphere, output_dir=tmp_path, stem="sphere")
    assert len(lods) == 4

    # Verify decreasing face counts
    face_counts = [lod.face_count for lod in lods]
    assert face_counts[0] == 1280
    assert face_counts[1] < face_counts[0]
    assert face_counts[2] < face_counts[1]
    assert face_counts[3] < face_counts[2]

    # Verify files exist on disk
    for lod in lods:
        assert Path(lod.mesh_path).exists()
        assert lod.geometric_error_chamfer >= 0.0


def test_pbr_material_baking(tmp_path):
    """Verify PBREstimator bakes full PBR material set and provenance map."""
    estimator = PBREstimator()
    albedo = np.full((128, 128, 3), [160, 160, 165], dtype=np.uint8)
    # Add a brighter highlight spot
    albedo[40:60, 40:60] = [240, 240, 245]

    prov_mask = np.zeros((128, 128), dtype=np.uint8)
    prov_mask[64:, :] = 255  # bottom half is AI estimated

    pbr_set = estimator.bake_complete_pbr(
        albedo_rgb=albedo,
        output_dir=tmp_path,
        stem="sample",
        provenance_mask=prov_mask,
        is_metallic_hint=False,
    )

    assert Path(pbr_set.albedo_path).exists()
    assert Path(pbr_set.normal_path).exists()
    assert Path(pbr_set.roughness_path).exists()
    assert Path(pbr_set.metallic_path).exists()
    assert Path(pbr_set.ambient_occlusion_path).exists()
    assert Path(pbr_set.provenance_map_path).exists()
    assert pbr_set.observed_texture_coverage_pct > 0.0
    assert pbr_set.estimated_texture_coverage_pct > 0.0


def test_seam_harmonization():
    """Verify harmonize_seam smoothly blends across transition boundary mask."""
    estimator = PBREstimator()
    # Sharp step texture: left is black (0), right is white (255)
    texture = np.zeros((64, 64), dtype=np.uint8)
    texture[:, 32:] = 255

    # Boundary seam is the vertical line at x = 32
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[:, 30:34] = 255

    harmonized = estimator.harmonize_seam(texture, mask, blend_radius=5)
    assert harmonized.shape == texture.shape
    # Border pixels near x=32 should have intermediate values between 0 and 255
    seam_val = harmonized[32, 32]
    assert 20 < seam_val < 235
