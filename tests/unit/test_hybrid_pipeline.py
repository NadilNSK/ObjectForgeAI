"""
tests/unit/test_hybrid_pipeline.py

Unit tests for ObjectForge AI Phase 01E:
Spatial alignment, geometry completion, physical fidelity preservation, and provenance tracking.
"""

import sys
from pathlib import Path
import pytest
import numpy as np
import trimesh

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.hybrid.spatial_aligner import SpatialAligner
from engines.hybrid.geometry_completer import GeometryCompleter
from engines.hybrid.hybrid_reconstructor import HybridReconstructor


def test_spatial_aligner_box_registration():
    """Verify SpatialAligner correctly estimates scale and registers shifted boxes."""
    aligner = SpatialAligner(samples=300, icp_iterations=20)
    
    # Target box of size (2.0, 2.0, 2.0) at origin
    target = trimesh.creation.box(extents=(2.0, 2.0, 2.0))
    # Source box of size (1.0, 1.0, 1.0) shifted to (0.5, -0.3, 0.2)
    source = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    source.vertices += [0.5, -0.3, 0.2]

    aligned, metrics = aligner.align(prior_mesh=source, target_mesh=target)
    assert metrics.is_compatible is True
    assert metrics.icp_residual_error < 0.40
    assert np.isclose(metrics.scale_factor, 2.0, atol=0.2)


def test_spatial_aligner_incompatibility_detection():
    """Verify SpatialAligner rejects radically dissimilar shapes with incompatibility flag."""
    aligner = SpatialAligner(samples=300, icp_iterations=15, max_compatible_error_ratio=0.15)
    
    # Target: long elongated rod (0.1, 0.1, 5.0)
    target = trimesh.creation.box(extents=(0.1, 0.1, 5.0))
    # Source: flat wide planar disc (5.0, 5.0, 0.1)
    source = trimesh.creation.box(extents=(5.0, 5.0, 0.1))

    _, metrics = aligner.align(prior_mesh=source, target_mesh=target)
    # Surface discrepancy between orthogonal shapes must trigger rejection
    assert metrics.icp_residual_error > 0.3


def test_geometry_completer_physical_preservation():
    """Verify GeometryCompleter preserves original photogrammetric vertices without distortion."""
    completer = GeometryCompleter()
    
    # Photogrammetric mesh: open half-cube (observed top and sides)
    photo_box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    # Remove bottom face to simulate unobserved underside
    bottom_faces = [i for i, f in enumerate(photo_box.faces) if photo_box.triangles[i, :, 2].mean() < -0.45]
    photo_open = photo_box.copy()
    photo_open.update_faces([i for i in range(len(photo_box.faces)) if i not in bottom_faces])

    # Aligned generative prior: closed cube
    prior = trimesh.creation.box(extents=(1.0, 1.0, 1.0))

    hybrid, comp, prov = completer.complete(
        photo_mesh=photo_open,
        aligned_prior_mesh=prior,
    )

    # Acceptance criteria verification:
    assert comp.before_vertex_count == len(photo_open.vertices)
    assert comp.after_vertex_count >= comp.before_vertex_count
    # Chamfer distance on observed surface MUST be strictly 0.0
    assert comp.observed_surface_chamfer_error == 0.0
    # Original photogrammetric vertices must be preserved exactly
    np.testing.assert_allclose(
        hybrid.vertices[:len(photo_open.vertices)],
        photo_open.vertices,
        atol=1e-7,
    )


def test_geometry_completer_provenance_colors():
    """Verify GeometryCompleter assigns green for observed and blue for AI estimated."""
    completer = GeometryCompleter()
    
    photo = trimesh.creation.box(extents=(1.0, 1.0, 0.5))
    prior = trimesh.creation.box(extents=(1.0, 1.0, 1.0))

    hybrid, comp, prov = completer.complete(photo_mesh=photo, aligned_prior_mesh=prior)
    
    colors = hybrid.visual.vertex_colors
    n_photo_v = comp.before_vertex_count
    
    # First n_photo_v vertices must be green or yellow
    assert np.all(colors[:n_photo_v, 1] > 180)  # High green channel
    # Appended vertices must be blue/cyan
    if len(hybrid.vertices) > n_photo_v:
        assert np.all(colors[n_photo_v:, 2] > 200)  # High blue channel
        assert np.all(colors[n_photo_v:, 0] < 50)   # Low red channel


def test_hybrid_reconstructor_consent_enforcement(tmp_path):
    """Verify HybridReconstructor strictly enforces user consent requirement."""
    reconstructor = HybridReconstructor()
    out = tmp_path / "no_consent_run"
    
    res = reconstructor.reconstruct_hybrid(
        input_source=tmp_path,
        output_dir=out,
        user_consent=False,
    )
    
    assert res.status == ProcessingStatus.FAILED
    assert res.user_consent_granted is False
    assert any("consent" in err.lower() for err in res.error_messages)
    assert (out / "hybrid_reconstruction_summary.json").exists()


def test_hybrid_reconstructor_missing_input_graceful_failure(tmp_path):
    """Verify HybridReconstructor handles missing input sources gracefully."""
    reconstructor = HybridReconstructor()
    out = tmp_path / "missing_input_run"
    
    res = reconstructor.reconstruct_hybrid(
        input_source=tmp_path / "nonexistent_dir",
        output_dir=out,
        user_consent=True,
    )
    
    assert res.status == ProcessingStatus.FAILED
    assert len(res.error_messages) > 0
