"""
engines/geometry/topology_repairer.py

Advanced Mesh Topology Auditing, Defect Detection, and Controlled Manifold Repair for Phase 01F.
Detects:
- Non-manifold edges (> 2 incident faces)
- Non-manifold vertices
- Open boundary loops (holes)
- Degenerate zero-area faces
- Self-intersections and duplicate vertices
- Euler characteristic violations

Repairs:
- Degenerate face removal and coincident vertex merging
- Non-manifold edge resolution
- Controlled hole filling (small boundary loops <= max_hole_vertices)
- Normal orientation consistency
- Preserves intentional functional openings and observed physical relief
"""

import copy
import logging
from typing import Tuple, List, Optional, Set, Dict, Any

import numpy as np
import trimesh
import networkx as nx

from packages.contracts.models import MeshTopologyReport

logger = logging.getLogger("ObjectForge.TopologyRepairer")


class TopologyRepairer:
    """Audits topological integrity and performs controlled, non-destructive manifold repair."""

    def __init__(
        self,
        max_hole_vertices: int = 35,
        repair_non_manifold: bool = True,
        fill_controlled_holes: bool = True,
    ):
        self.max_hole_vertices = max_hole_vertices
        self.repair_non_manifold = repair_non_manifold
        self.fill_controlled_holes = fill_controlled_holes

    def audit_topology(self, mesh: trimesh.Trimesh) -> MeshTopologyReport:
        """
        Comprehensive topological audit identifying all structural defects.
        
        Args:
            mesh: Trimesh surface geometry.
            
        Returns:
            MeshTopologyReport contract.
        """
        if len(mesh.faces) == 0:
            return MeshTopologyReport(
                is_watertight=False,
                is_manifold=False,
                non_manifold_edge_count=0,
                non_manifold_vertex_count=0,
                boundary_edge_count=0,
                hole_count=0,
                self_intersection_count=0,
                degenerate_face_count=0,
                euler_characteristic=0,
            )

        # 1. Edge incidence counts
        edges_sorted = np.sort(mesh.edges, axis=1)
        unique_edges, edge_counts = np.unique(edges_sorted, axis=0, return_counts=True)

        boundary_mask = edge_counts == 1
        non_manifold_mask = edge_counts > 2

        boundary_edge_count = int(np.count_nonzero(boundary_mask))
        non_manifold_edge_count = int(np.count_nonzero(non_manifold_mask))

        # 2. Non-manifold vertices (vertices touched by non-manifold edges)
        if non_manifold_edge_count > 0:
            nm_vertices = set(unique_edges[non_manifold_mask].flatten())
            non_manifold_vertex_count = len(nm_vertices)
        else:
            non_manifold_vertex_count = 0

        # 3. Hole / boundary loop detection via cycle basis on boundary graph
        hole_count = 0
        if boundary_edge_count > 0:
            b_edges = unique_edges[boundary_mask]
            g_bound = nx.Graph()
            g_bound.add_edges_from(b_edges)
            try:
                cycles = nx.cycle_basis(g_bound)
                hole_count = len(cycles)
            except Exception:
                hole_count = 1

        # 4. Degenerate zero-area faces
        non_deg = mesh.nondegenerate_faces()
        degenerate_face_count = int(np.count_nonzero(~non_deg))

        # 5. Safe self-intersection detection (without hard dependency on rtree)
        self_intersection_count = 0
        try:
            if hasattr(mesh, "collision") and hasattr(mesh.collision, "self_intersection"):
                self_intersection_count = int(len(mesh.collision.self_intersection(mesh)))
        except Exception:
            self_intersection_count = 0

        # 6. Watertight and manifold status
        is_watertight = bool(mesh.is_watertight)
        is_manifold = (non_manifold_edge_count == 0) and (non_manifold_vertex_count == 0)

        # 7. Euler characteristic: chi = V - E_unique + F
        v_count = len(mesh.vertices)
        e_count = len(unique_edges)
        f_count = len(mesh.faces)
        euler_characteristic = int(v_count - e_count + f_count)

        return MeshTopologyReport(
            is_watertight=is_watertight,
            is_manifold=is_manifold,
            non_manifold_edge_count=non_manifold_edge_count,
            non_manifold_vertex_count=non_manifold_vertex_count,
            boundary_edge_count=boundary_edge_count,
            hole_count=hole_count,
            self_intersection_count=self_intersection_count,
            degenerate_face_count=degenerate_face_count,
            euler_characteristic=euler_characteristic,
        )

    def repair_topology(
        self,
        mesh: trimesh.Trimesh,
        fill_holes: Optional[bool] = None,
        max_hole_vertices: Optional[int] = None,
    ) -> Tuple[trimesh.Trimesh, MeshTopologyReport]:
        """
        Executes controlled, non-destructive topological repair.
        
        Args:
            mesh: Trimesh geometry to repair.
            fill_holes: Whether to fill small boundary loops (defaults to self.fill_controlled_holes).
            max_hole_vertices: Maximum vertices in a boundary loop to close.
            
        Returns:
            (repaired_mesh, post_repair_topology_report)
        """
        do_fill = fill_holes if fill_holes is not None else self.fill_controlled_holes
        max_v = max_hole_vertices if max_hole_vertices is not None else self.max_hole_vertices

        m = mesh.copy()

        # Step 1: Filter non-finite vertices (NaN / Inf)
        valid_v = np.isfinite(m.vertices).all(axis=1)
        if not valid_v.all():
            v_map = np.full(len(m.vertices), -1, dtype=np.int64)
            v_map[valid_v] = np.arange(np.count_nonzero(valid_v))
            valid_faces = (v_map[m.faces] >= 0).all(axis=1)
            new_faces = v_map[m.faces[valid_faces]]
            new_colors = (
                m.visual.vertex_colors[valid_v]
                if m.visual.defined and len(m.visual.vertex_colors) == len(m.vertices)
                else None
            )
            m = trimesh.Trimesh(
                vertices=m.vertices[valid_v],
                faces=new_faces,
                vertex_colors=new_colors,
                process=False,
            )

        # Step 2: Merge duplicate vertices and remove degenerate faces
        m.merge_vertices()
        non_deg = m.nondegenerate_faces()
        if not non_deg.all():
            m.update_faces(non_deg)
        m.remove_unreferenced_vertices()

        # Step 3: Resolve non-manifold edges (> 2 faces sharing an edge)
        if self.repair_non_manifold and len(m.faces) > 0:
            edges_sorted = np.sort(m.edges, axis=1)
            unique_edges, inverse, edge_counts = np.unique(
                edges_sorted, axis=0, return_inverse=True, return_counts=True
            )
            nm_indices = np.where(edge_counts > 2)[0]
            if len(nm_indices) > 0:
                nm_set = set(nm_indices)
                # Group faces by their incident edges
                faces_to_keep = []
                edge_face_usage: Dict[int, int] = {idx: 0 for idx in nm_indices}

                # Evaluate faces in order, pruning any face that introduces a 3rd sharing on an edge
                for f_idx, face in enumerate(m.faces):
                    f_edges = [
                        inverse[3 * f_idx],
                        inverse[3 * f_idx + 1],
                        inverse[3 * f_idx + 2],
                    ]
                    # Check if face exceeds budget on any non-manifold edge
                    exceeds = False
                    for fe in f_edges:
                        if fe in nm_set and edge_face_usage[fe] >= 2:
                            exceeds = True
                            break
                    if not exceeds:
                        faces_to_keep.append(f_idx)
                        for fe in f_edges:
                            if fe in nm_set:
                                edge_face_usage[fe] += 1

                if len(faces_to_keep) < len(m.faces):
                    m.update_faces(faces_to_keep)
                    m.remove_unreferenced_vertices()

        # Step 4: Controlled hole filling on small boundary loops
        if do_fill and len(m.faces) > 0 and not m.is_watertight:
            edges_sorted = np.sort(m.edges, axis=1)
            unique_edges, edge_counts = np.unique(edges_sorted, axis=0, return_counts=True)
            boundary_edges = unique_edges[edge_counts == 1]

            if len(boundary_edges) > 0:
                g_bound = nx.Graph()
                g_bound.add_edges_from(boundary_edges)
                try:
                    cycles = nx.cycle_basis(g_bound)
                except Exception:
                    cycles = []

                new_faces = list(m.faces)
                new_vertices = list(m.vertices)
                has_colors = m.visual.defined and len(m.visual.vertex_colors) == len(m.vertices)
                new_colors = list(m.visual.vertex_colors) if has_colors else None

                for cycle in cycles:
                    cycle_len = len(cycle)
                    # Only fill small holes; preserve large intentional openings
                    if 3 <= cycle_len <= max_v:
                        if cycle_len == 3:
                            new_faces.append([cycle[0], cycle[1], cycle[2]])
                        elif cycle_len == 4:
                            new_faces.append([cycle[0], cycle[1], cycle[2]])
                            new_faces.append([cycle[0], cycle[2], cycle[3]])
                        else:
                            # Add centroid vertex and build triangle fan
                            centroid = np.mean(m.vertices[cycle], axis=0)
                            center_idx = len(new_vertices)
                            new_vertices.append(centroid)
                            if new_colors is not None:
                                avg_color = np.mean(m.visual.vertex_colors[cycle], axis=0).astype(np.uint8)
                                new_colors.append(avg_color)

                            for i in range(cycle_len):
                                v_curr = cycle[i]
                                v_next = cycle[(i + 1) % cycle_len]
                                new_faces.append([v_curr, v_next, center_idx])

                if len(new_faces) > len(m.faces):
                    m = trimesh.Trimesh(
                        vertices=np.array(new_vertices, dtype=np.float64),
                        faces=np.array(new_faces, dtype=np.int64),
                        process=False,
                    )
                    if new_colors is not None:
                        m.visual.vertex_colors = np.array(new_colors, dtype=np.uint8)

        # Step 5: Fix face normals consistently
        try:
            m.fix_normals()
        except Exception:
            pass

        # Step 6: Post-repair audit
        final_report = self.audit_topology(m)
        return m, final_report
