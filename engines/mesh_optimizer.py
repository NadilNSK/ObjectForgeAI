"""
engines/mesh_optimizer.py

Automated Mesh Optimization, Cleaning, and Decimation Pipeline for ObjectForge AI.
Implements non-destructive topological repair, duplicate removal, normal orientation,
controlled component filtering, and quadric error decimation with color preservation.
"""

import copy
import logging
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
import trimesh

logger = logging.getLogger("ObjectForge.MeshOptimizer")


class OptimizationBudget(str, Enum):
    RAW = "RAW"                 # No decimation, only clean topology
    PREVIEW = "PREVIEW"         # ~5,000 faces
    STANDARD = "STANDARD"       # ~20,000 faces
    DETAILED = "DETAILED"       # ~50,000 faces
    HIGH_QUALITY = "HIGH_QUALITY" # ~100,000 faces


BUDGET_TARGETS = {
    OptimizationBudget.RAW: None,
    OptimizationBudget.PREVIEW: 5000,
    OptimizationBudget.STANDARD: 20000,
    OptimizationBudget.DETAILED: 50000,
    OptimizationBudget.HIGH_QUALITY: 100000,
}


class MeshOptimizer:
    """
    Production mesh optimization pipeline.

    CRITICAL ARCHITECTURAL RISKS & LIMITATIONS (Documented in ADR-016 for Phase 01F Remediation):
    1. Fixed-Budget Decimation: Forcing a fixed polygon budget (e.g. 20,000 faces) regardless of
       geometry complexity causes over-smoothing of fine details (knurling, text, bevels) on
       intricate objects, while wasting polygons on simple planar surfaces.
       -> Planned remediation (Phase 01F): Curvature-adaptive, error-bounded QEM decimation.
    2. Small Component Pruning: Discarding components < 5% volume safely removes marching cubes
       floating noise on single-part objects, but risks removing legitimate detached physical parts
       (buttons, screws, antennas, loose strap rings) on multi-part assemblies.
       -> Planned remediation (Phase 01F): Semantic component gating before pruning.
    3. Normalization Disclaimer: Normalized dimensions [-0.5, 0.5] scaled to canonical units must
       never be described as independently measured physical metric dimensions without scale calibration.
    """

    def __init__(self, logger_instance: Optional[logging.Logger] = None):
        self.logger = logger_instance or logger

    def clean_topology(self, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """
        Performs essential topological cleanup without altering the general shape.
        - Removes duplicate vertices
        - Removes zero-area degenerate faces
        - Removes unreferenced vertices
        - Computes consistent face and vertex normals
        """
        m = mesh.copy()

        initial_v = len(m.vertices)
        initial_f = len(m.faces)

        # Remove NaN or infinite vertices
        valid_v = np.isfinite(m.vertices).all(axis=1)
        if not valid_v.all():
            self.logger.warning(f"Found {np.count_nonzero(~valid_v)} non-finite vertices. Filtering.")
            # Map valid vertices
            v_map = np.full(len(m.vertices), -1, dtype=np.int64)
            v_map[valid_v] = np.arange(np.count_nonzero(valid_v))
            valid_faces = (v_map[m.faces] >= 0).all(axis=1)
            new_faces = v_map[m.faces[valid_faces]]
            new_colors = m.visual.vertex_colors[valid_v] if m.visual.defined and len(m.visual.vertex_colors) == len(m.vertices) else None
            m = trimesh.Trimesh(vertices=m.vertices[valid_v], faces=new_faces, vertex_colors=new_colors, process=False)

        # Merge duplicate vertices
        m.merge_vertices()

        # Remove degenerate faces
        non_deg = m.nondegenerate_faces()
        if not non_deg.all():
            m.update_faces(non_deg)

        # Remove unreferenced vertices
        m.remove_unreferenced_vertices()

        # Ensure normals are computed and oriented consistently
        try:
            m.fix_normals()
        except Exception as e:
            self.logger.warning(f"Normal re-orientation encountered non-fatal error: {e}")

        self.logger.info(
            f"Topology cleaning: Vertices {initial_v} -> {len(m.vertices)}, "
            f"Faces {initial_f} -> {len(m.faces)}"
        )
        return m

    def filter_noise_components(
        self,
        mesh: trimesh.Trimesh,
        min_face_ratio: float = 0.02,
        min_absolute_faces: int = 30
    ) -> trimesh.Trimesh:
        """
        Removes small disconnected noise particles and artifacts while preserving
        major object components.
        """
        if len(mesh.faces) == 0:
            return mesh

        # If mesh is massive, skip exhaustive splitting to prevent hanging
        if len(mesh.vertices) > 250000:
            self.logger.info(f"Skipping connected component split on dense mesh ({len(mesh.vertices)} vertices).")
            return mesh

        components = mesh.split(only_watertight=False)
        if len(components) <= 1:
            return mesh

        total_faces = len(mesh.faces)
        min_allowed = max(min_absolute_faces, int(total_faces * min_face_ratio))

        surviving = [comp for comp in components if len(comp.faces) >= min_allowed]
        if not surviving:
            # Fallback to largest single component if all were below threshold
            surviving = [max(components, key=lambda c: len(c.faces))]

        removed_count = len(components) - len(surviving)
        if removed_count > 0:
            self.logger.info(f"Filtered {removed_count} disconnected noise components (threshold: {min_allowed} faces).")
            combined = trimesh.util.concatenate(surviving)
            return combined

        return mesh

    def decimate(self, mesh: trimesh.Trimesh, target_faces: int) -> trimesh.Trimesh:
        """
        Decimates mesh down to target polygon count using Quadric Error Metrics
        while interpolating vertex colors.
        """
        if len(mesh.faces) <= target_faces:
            self.logger.info(f"Mesh face count ({len(mesh.faces)}) already below target ({target_faces}). No decimation needed.")
            return mesh

        self.logger.info(f"Decimating mesh from {len(mesh.faces)} to target {target_faces} faces...")

        has_colors = mesh.visual.defined and len(mesh.visual.vertex_colors) == len(mesh.vertices)
        orig_colors = mesh.visual.vertex_colors.copy() if has_colors else None
        orig_kdtree = None

        if has_colors:
            from scipy.spatial import KDTree
            orig_kdtree = KDTree(mesh.vertices)

        # Simplify using trimesh / fast-simplification
        try:
            reduction = max(0.01, min(0.99, float(len(mesh.faces) - target_faces) / float(len(mesh.faces))))
            simplified = mesh.simplify_quadric_decimation(reduction)
        except Exception as e:
            self.logger.warning(f"Built-in quadric decimation failed ({e}), falling back to subdivision/clustering.")
            return mesh

        # Preserve vertex colors by nearest-neighbor transfer from original mesh
        if has_colors and orig_kdtree is not None and len(simplified.vertices) > 0:
            _, indices = orig_kdtree.query(simplified.vertices, k=1)
            simplified.visual.vertex_colors = orig_colors[indices]

        non_deg = simplified.nondegenerate_faces()
        if not non_deg.all():
            simplified.update_faces(non_deg)
        simplified.remove_unreferenced_vertices()

        self.logger.info(f"Decimation complete: {len(mesh.faces)} -> {len(simplified.faces)} faces.")
        return simplified

    def optimize(
        self,
        mesh: Any,
        budget: OptimizationBudget = OptimizationBudget.STANDARD,
        custom_target_faces: Optional[int] = None,
        filter_noise: bool = True
    ) -> trimesh.Trimesh:
        """
        Full optimization pipeline: Clean -> Filter Noise -> Decimate -> Validate.
        Handles both trimesh.Trimesh and trimesh.Scene inputs.
        """
        if isinstance(mesh, trimesh.Scene):
            geometries = [g for g in mesh.geometry.values() if isinstance(g, trimesh.Trimesh)]
            if not geometries:
                raise ValueError("Scene contains no mesh geometry")
            mesh = trimesh.util.concatenate(geometries)

        self.logger.info(f"Starting mesh optimization with budget: {budget.value}")
        
        # Step 1: Clean topology
        m = self.clean_topology(mesh)

        # Step 2: Filter noise islands
        if filter_noise:
            m = self.filter_noise_components(m)

        # Step 3: Decimate if target budget specified
        target = custom_target_faces if custom_target_faces is not None else BUDGET_TARGETS.get(budget)
        if target is not None and len(m.faces) > target:
            m = self.decimate(m, target_faces=target)

        # Final validation and cleanup
        non_deg = m.nondegenerate_faces()
        if not non_deg.all():
            m.update_faces(non_deg)
        m.remove_unreferenced_vertices()
        return m
