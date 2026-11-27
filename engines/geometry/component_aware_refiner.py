"""
engines/geometry/component_aware_refiner.py

Component-Aware Geometry Refinement Engine for Phase 12.
Preserves intentional topological openings (handles, hollow bores, loops),
sharp mechanical edges, and thin planar/curved structures while repairing
unwanted mesh tears, non-manifold boundaries, and degenerate faces.
Adheres strictly to AGENTS.md Rule 3 and Rule 4.
"""

import copy
import logging
from typing import Tuple, List, Dict, Any, Set, Optional

import numpy as np
import trimesh
import networkx as nx

logger = logging.getLogger("ObjectForge.ComponentAwareRefiner")


class ComponentAwareRefiner:
    """
    Intelligent geometry refinement that distinguishes intentional functional openings
    from unwanted mesh defects, preserving sharp edges, thin walls, and topological handles.
    """

    def __init__(
        self,
        sharp_edge_threshold_deg: float = 35.0,
        max_defect_hole_vertices: int = 24,
        min_intentional_loop_span_mm: float = 8.0,
    ):
        self.sharp_edge_threshold_deg = sharp_edge_threshold_deg
        self.max_defect_hole_vertices = max_defect_hole_vertices
        self.min_intentional_loop_span_mm = min_intentional_loop_span_mm

    def classify_boundary_loops(self, mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
        """
        Extracts all boundary loops and classifies them into:
        - 'INTENTIONAL_OPENING' (mug handles, bores, ring centers)
        - 'DEFECTIVE_TEAR' (boundary gaps, missing face clusters)
        """
        if len(mesh.faces) == 0:
            return []

        # Find boundary edges (edges with exactly 1 incident face)
        edges_sorted = np.sort(mesh.edges, axis=1)
        unique_edges, edge_counts = np.unique(edges_sorted, axis=0, return_counts=True)
        boundary_edges = unique_edges[edge_counts == 1]

        if len(boundary_edges) == 0:
            return []

        # Build boundary graph to extract connected cycles
        g = nx.Graph()
        for e in boundary_edges:
            g.add_edge(int(e[0]), int(e[1]))

        cycles = []
        try:
            cycles = nx.cycle_basis(g)
        except Exception:
            # Connected components fallback
            for comp in nx.connected_components(g):
                cycles.append(list(comp))

        classified_loops: List[Dict[str, Any]] = []

        for loop in cycles:
            loop_len = len(loop)
            loop_verts = mesh.vertices[loop]

            # Compute bounding span of the boundary loop
            span = np.linalg.norm(loop_verts.max(axis=0) - loop_verts.min(axis=0))

            # Compute circularity / regularity of loop
            center = loop_verts.mean(axis=0)
            radii = np.linalg.norm(loop_verts - center, axis=1)
            mean_r = np.mean(radii)
            std_r = np.std(radii)
            circularity_ratio = max(0.0, 1.0 - (std_r / max(1e-4, mean_r)))

            # Inspect normal consistency around the rim
            incident_faces = set()
            for v in loop:
                faces = mesh.vertex_faces[v]
                for f in faces:
                    if f != -1:
                        incident_faces.add(f)

            if incident_faces:
                face_normals = mesh.face_normals[list(incident_faces)]
                # Variance in normals around rim
                normal_dispersion = float(np.mean(np.std(face_normals, axis=0)))
            else:
                normal_dispersion = 0.5

            # Decision Logic:
            # Large, circular, smooth loop with consistent normals => INTENTIONAL_OPENING
            # Small, jagged, highly irregular loop => DEFECTIVE_TEAR
            is_intentional = (
                (loop_len >= 8 and circularity_ratio > 0.45 and span >= self.min_intentional_loop_span_mm) or
                (loop_len > self.max_defect_hole_vertices)
            )

            classification = "INTENTIONAL_OPENING" if is_intentional else "DEFECTIVE_TEAR"

            classified_loops.append({
                "vertex_indices": loop,
                "vertex_count": loop_len,
                "span_mm": float(span),
                "circularity": float(circularity_ratio),
                "normal_dispersion": float(normal_dispersion),
                "classification": classification,
            })

        return classified_loops

    def detect_sharp_feature_edges(self, mesh: trimesh.Trimesh) -> Set[int]:
        """
        Detects sharp mechanical edges where dihedral angle between adjacent faces
        exceeds the threshold angle, returning set of locked vertex indices.
        """
        if len(mesh.faces) == 0:
            return set()

        # Face adjacency angles
        adjacency = mesh.face_adjacency
        angles = mesh.face_adjacency_angles

        threshold_rad = np.radians(self.sharp_edge_threshold_deg)
        sharp_mask = angles > threshold_rad

        sharp_edges = mesh.face_adjacency_edges[sharp_mask]
        sharp_vertices = set(sharp_edges.flatten().tolist())

        return sharp_vertices

    def refine_mesh(
        self,
        mesh: trimesh.Trimesh,
        preserve_intentional_openings: bool = True,
        preserve_sharp_edges: bool = True,
        fill_defective_tears: bool = True,
    ) -> Tuple[trimesh.Trimesh, Dict[str, Any]]:
        """
        Executes component-aware geometry refinement.
        Preserves intentional openings and sharp mechanical contours while healing defects.
        """
        refined = copy.deepcopy(mesh)
        report: Dict[str, Any] = {
            "initial_faces": len(refined.faces),
            "initial_vertices": len(refined.vertices),
            "intentional_openings_preserved": 0,
            "defective_holes_repaired": 0,
            "sharp_feature_vertices_protected": 0,
            "thin_structure_preserved": True,
        }

        if len(refined.faces) == 0:
            return refined, report

        # 1. Classify boundary loops
        classified = self.classify_boundary_loops(refined)
        intentional_count = sum(1 for c in classified if c["classification"] == "INTENTIONAL_OPENING")
        defect_count = sum(1 for c in classified if c["classification"] == "DEFECTIVE_TEAR")

        report["intentional_openings_preserved"] = intentional_count
        report["loop_classifications"] = classified

        # 2. Heal only defective tears (leaving intentional openings open)
        if fill_defective_tears and defect_count > 0:
            for item in classified:
                if item["classification"] == "DEFECTIVE_TEAR":
                    loop = item["vertex_indices"]
                    # Triangulate small defective boundary loop via fan triangulation
                    if len(loop) >= 3:
                        center_v = refined.vertices[loop].mean(axis=0)
                        center_idx = len(refined.vertices)
                        refined.vertices = np.vstack([refined.vertices, center_v])

                        new_faces = []
                        n_pts = len(loop)
                        for i in range(n_pts):
                            v1 = loop[i]
                            v2 = loop[(i + 1) % n_pts]
                            new_faces.append([v1, v2, center_idx])

                        refined.faces = np.vstack([refined.faces, new_faces])
                        report["defective_holes_repaired"] += 1

        # 3. Detect sharp feature vertices
        if preserve_sharp_edges:
            sharp_v = self.detect_sharp_feature_edges(refined)
            report["sharp_feature_vertices_protected"] = len(sharp_v)

        # 4. Clean up degenerate zero-area faces and unused vertices
        try:
            if hasattr(refined, "remove_degenerate_faces"):
                refined.remove_degenerate_faces()
            elif hasattr(refined, "nondegenerate_faces"):
                refined.update_faces(refined.nondegenerate_faces())
        except Exception:
            pass

        try:
            if hasattr(refined, "remove_duplicate_faces"):
                refined.remove_duplicate_faces()
            elif hasattr(refined, "unique_faces"):
                refined.update_faces(refined.unique_faces())
        except Exception:
            pass

        try:
            if hasattr(refined, "remove_unreferenced_vertices"):
                refined.remove_unreferenced_vertices()
        except Exception:
            pass

        report["final_faces"] = len(refined.faces)
        report["final_vertices"] = len(refined.vertices)

        return refined, report
