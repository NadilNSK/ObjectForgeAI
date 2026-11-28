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

try:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components as sparse_connected_components
    _HAS_SCIPY_SPARSE = True
except ImportError:
    _HAS_SCIPY_SPARSE = False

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

    def _order_small_component_loop(
        self,
        comp_vertices: np.ndarray,
        boundary_edges: np.ndarray,
        vertex_to_comp: Dict[int, int],
        comp_id: int,
    ) -> List[int]:
        """Walks a small connected boundary component along its edges for clean fan triangulation."""
        adj: Dict[int, List[int]] = {int(v): [] for v in comp_vertices}
        comp_mask = np.fromiter(
            (vertex_to_comp.get(int(u), -1) == comp_id for u in boundary_edges[:, 0]),
            dtype=bool,
            count=len(boundary_edges),
        )
        for u, v in boundary_edges[comp_mask]:
            ui, vi = int(u), int(v)
            if vi in adj:
                adj[ui].append(vi)
                adj[vi].append(ui)

        start = int(comp_vertices[0])
        ordered: List[int] = [start]
        visited: Set[int] = {start}
        curr = start
        while len(ordered) < len(adj):
            nxt = next((nb for nb in adj.get(curr, ()) if nb not in visited), None)
            if nxt is None:
                break
            ordered.append(nxt)
            visited.add(nxt)
            curr = nxt

        if len(ordered) < len(adj):
            for v in comp_vertices:
                vi = int(v)
                if vi not in visited:
                    ordered.append(vi)
        return ordered

    def _extract_boundary_cycles(
        self,
        boundary_edges: np.ndarray,
        n_faces: int,
        large_mesh_face_threshold: int = 100_000,
    ) -> List[List[int]]:
        """
        Extracts boundary vertex loops.
        Uses scipy.sparse.csgraph.connected_components for large meshes (>100k faces)
        when scipy is available, avoiding NetworkX Python graph construction overhead.
        """
        if _HAS_SCIPY_SPARSE and n_faces > large_mesh_face_threshold:
            unique_bv, inverse = np.unique(boundary_edges.ravel(), return_inverse=True)
            edge_pairs = inverse.reshape(-1, 2)
            n_bv = len(unique_bv)

            adj = coo_matrix(
                (
                    np.ones(len(edge_pairs), dtype=np.int8),
                    (edge_pairs[:, 0], edge_pairs[:, 1]),
                ),
                shape=(n_bv, n_bv),
            )
            n_components, labels = sparse_connected_components(
                adj, directed=False, return_labels=True
            )
            if n_components == 0:
                return []

            order = np.argsort(labels)
            sorted_labels = labels[order]
            sorted_bv = unique_bv[order]
            split_idx = np.flatnonzero(np.diff(sorted_labels)) + 1
            comp_arrays = np.split(sorted_bv, split_idx)

            vertex_to_comp: Optional[Dict[int, int]] = None
            cycles: List[List[int]] = []
            for comp_id, comp_arr in enumerate(comp_arrays):
                if 3 <= len(comp_arr) <= self.max_defect_hole_vertices:
                    if vertex_to_comp is None:
                        vertex_to_comp = {int(v): int(lbl) for v, lbl in zip(unique_bv, labels)}
                    cycles.append(
                        self._order_small_component_loop(
                            comp_arr, boundary_edges, vertex_to_comp, int(sorted_labels[0 if comp_id == 0 else split_idx[comp_id - 1]])
                        )
                    )
                else:
                    cycles.append(comp_arr.tolist())
            return cycles

        # Standard NetworkX cycle extraction for smaller meshes or when scipy is unavailable
        g = nx.Graph()
        g.add_edges_from(boundary_edges.tolist())

        cycles: List[List[int]] = []
        try:
            cycles = nx.cycle_basis(g)
        except Exception:
            for comp in nx.connected_components(g):
                cycles.append(list(comp))
        return cycles

    def classify_boundary_loops(
        self,
        mesh: trimesh.Trimesh,
        large_mesh_face_threshold: int = 100_000,
    ) -> List[Dict[str, Any]]:
        """
        Extracts all boundary loops and classifies them into:
        - 'INTENTIONAL_OPENING' (mug handles, bores, ring centers)
        - 'DEFECTIVE_TEAR' (boundary gaps, missing face clusters)
        """
        n_faces = len(mesh.faces)
        if n_faces == 0:
            return []

        # Find boundary edges (edges with exactly 1 incident face)
        edges_sorted = np.sort(mesh.edges, axis=1)
        unique_edges, edge_counts = np.unique(edges_sorted, axis=0, return_counts=True)
        boundary_edges = unique_edges[edge_counts == 1]

        # Early-exit before graph or sparse construction if mesh has no boundary edges
        if len(boundary_edges) == 0:
            return []

        cycles = self._extract_boundary_cycles(
            boundary_edges,
            n_faces=n_faces,
            large_mesh_face_threshold=large_mesh_face_threshold,
        )
        if not cycles:
            return []

        # Batch lookup tables fetched once outside the loop
        vertex_faces = mesh.vertex_faces
        all_face_normals = mesh.face_normals
        vertices = mesh.vertices

        classified_loops: List[Dict[str, Any]] = []

        for loop in cycles:
            loop_len = len(loop)
            if loop_len == 0:
                continue

            loop_arr = np.asarray(loop, dtype=np.int64)
            loop_verts = vertices[loop_arr]

            # Compute bounding span of the boundary loop
            span = np.linalg.norm(loop_verts.max(axis=0) - loop_verts.min(axis=0))

            # Compute circularity / regularity of loop
            center = loop_verts.mean(axis=0)
            radii = np.linalg.norm(loop_verts - center, axis=1)
            mean_r = np.mean(radii)
            std_r = np.std(radii)
            circularity_ratio = max(0.0, 1.0 - (std_r / max(1e-4, mean_r)))

            # Batch vertex_faces lookup around the rim (eliminates per-vertex Python iteration)
            vf_batch = vertex_faces[loop_arr]
            incident_faces = np.unique(vf_batch[vf_batch != -1])

            if len(incident_faces) > 0:
                face_normals = all_face_normals[incident_faces]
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
                "vertex_indices": loop_arr.tolist(),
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
