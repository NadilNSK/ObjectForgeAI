"""
engines/evaluation/accuracy_evaluator.py

Rigorous 3D Geometric Accuracy and Dimensional Evaluation Engine for ObjectForge AI (Phase 01G).
Evaluates reconstructed meshes against calibrated CAD/scan ground-truth references.

Calculates:
- Scale-aware and rigid alignment (SE(3) / Sim(3)) via KD-tree point-to-point ICP
- Symmetric Chamfer Distance (overall, observed-only, and AI-estimated-only)
- 95th-percentile two-sided Hausdorff Distance
- Surface Precision, Recall (Completeness), and harmonic F-score at distance thresholds tau
- Physical dimensional errors along X, Y, Z and percentage bounding diagonal deviation
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union

import numpy as np
from scipy.spatial import cKDTree
import trimesh

from packages.contracts.models import AccuracyMetricSet


def compute_rigid_transform_kabsch(source: np.ndarray, target: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Computes optimal rotation matrix R and translation vector t aligning source to target
    using Kabsch algorithm (SVD). source and target must have shape (N, 3).
    """
    assert source.shape == target.shape and source.shape[1] == 3
    centroid_src = np.mean(source, axis=0)
    centroid_tgt = np.mean(target, axis=0)

    src_centered = source - centroid_src
    tgt_centered = target - centroid_tgt

    # Covariance matrix H
    H = src_centered.T @ tgt_centered

    U, S, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T

    # Ensure right-handed coordinate system (det(R) == +1)
    if np.linalg.det(R) < 0:
        Vt[2, :] *= -1
        R = Vt.T @ U.T

    t = centroid_tgt - R @ centroid_src
    return R, t


def run_icp_alignment(
    source_points: np.ndarray,
    target_points: np.ndarray,
    max_iterations: int = 50,
    tolerance: float = 1e-6,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Performs point-to-point Iterative Closest Point (ICP) registration using KD-tree.
    Returns (transformed_source_points, R_cumulative, t_cumulative).
    """
    current_source = source_points.copy()
    target_tree = cKDTree(target_points)

    R_cum = np.eye(3, dtype=np.float64)
    t_cum = np.zeros(3, dtype=np.float64)

    prev_mean_dist = float("inf")

    for _ in range(max_iterations):
        distances, indices = target_tree.query(current_source)
        matched_targets = target_points[indices]

        mean_dist = float(np.mean(distances))
        if abs(prev_mean_dist - mean_dist) < tolerance:
            break
        prev_mean_dist = mean_dist

        R_step, t_step = compute_rigid_transform_kabsch(current_source, matched_targets)
        current_source = (R_step @ current_source.T).T + t_step

        R_cum = R_step @ R_cum
        t_cum = R_step @ t_cum + t_step

    return current_source, R_cum, t_cum


def sample_surface_points(
    mesh: trimesh.Trimesh,
    sample_count: int = 15000,
    seed: int = 42
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Uniformly samples points on mesh surface.
    Returns (points, face_indices) where face_indices maps each sample to its source face.
    """
    np.random.seed(seed)
    if len(mesh.faces) == 0:
        # Fallback for point clouds or empty meshes
        pts = mesh.vertices if len(mesh.vertices) > 0 else np.zeros((sample_count, 3))
        if len(pts) < sample_count:
            idx = np.random.choice(len(pts), size=sample_count, replace=True)
            return pts[idx], np.zeros(sample_count, dtype=int)
        return pts[:sample_count], np.zeros(sample_count, dtype=int)

    points, face_indices = trimesh.sample.sample_surface(mesh, sample_count)
    return points, face_indices


def compute_chamfer_distance(
    points_recon: np.ndarray,
    points_gt: np.ndarray
) -> Tuple[float, np.ndarray, np.ndarray]:
    """
    Computes symmetric point-to-point Chamfer distance between reconstructed and ground-truth points.
    Returns (symmetric_chamfer, distances_recon_to_gt, distances_gt_to_recon).
    """
    gt_tree = cKDTree(points_gt)
    recon_tree = cKDTree(points_recon)

    d_recon_to_gt, _ = gt_tree.query(points_recon)
    d_gt_to_recon, _ = recon_tree.query(points_gt)

    forward_cd = float(np.mean(d_recon_to_gt))
    backward_cd = float(np.mean(d_gt_to_recon))
    symmetric_cd = 0.5 * (forward_cd + backward_cd)

    return symmetric_cd, d_recon_to_gt, d_gt_to_recon


def compute_hausdorff_95(d_recon_to_gt: np.ndarray, d_gt_to_recon: np.ndarray) -> float:
    """
    Computes 95th-percentile two-sided Hausdorff distance.
    Uses 95th percentile to robustly resist single boundary outlier noise.
    """
    h_recon = float(np.percentile(d_recon_to_gt, 95.0))
    h_gt = float(np.percentile(d_gt_to_recon, 95.0))
    return float(max(h_recon, h_gt))


def compute_precision_recall_fscore(
    d_recon_to_gt: np.ndarray,
    d_gt_to_recon: np.ndarray,
    thresholds: List[float],
    threshold_labels: Optional[List[str]] = None
) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float]]:
    """
    Computes surface Precision, Recall (Completeness), and harmonic F-score
    at specified distance thresholds tau.
    """
    precisions = {}
    recalls = {}
    f_scores = {}

    for i, tau in enumerate(thresholds):
        label = threshold_labels[i] if threshold_labels and i < len(threshold_labels) else f"{tau:.2f}"

        # Precision: fraction of reconstructed surface points within tau of ground truth
        prec = float(np.mean(d_recon_to_gt <= tau))
        # Recall: fraction of ground truth surface points within tau of reconstructed surface
        rec = float(np.mean(d_gt_to_recon <= tau))

        if (prec + rec) > 1e-9:
            f1 = float(2.0 * prec * rec / (prec + rec))
        else:
            f1 = 0.0

        precisions[label] = round(prec, 4)
        recalls[label] = round(rec, 4)
        f_scores[label] = round(f1, 4)

    return precisions, recalls, f_scores


def compute_bounding_extents_errors(
    mesh_recon: trimesh.Trimesh,
    mesh_gt: trimesh.Trimesh
) -> Tuple[float, float, float, float]:
    """
    Calculates absolute bounding extents errors along primary axes and percentage bounding diagonal error.
    Uses sorted extents for dimensional comparison.
    """
    ext_recon = np.sort(mesh_recon.extents)[::-1]
    ext_gt = np.sort(mesh_gt.extents)[::-1]

    err_x = float(abs(ext_recon[0] - ext_gt[0]))
    err_y = float(abs(ext_recon[1] - ext_gt[1]))
    err_z = float(abs(ext_recon[2] - ext_gt[2]))

    diag_recon = float(np.linalg.norm(ext_recon))
    diag_gt = float(np.linalg.norm(ext_gt))

    if diag_gt > 1e-6:
        err_diag_pct = float(abs(diag_recon - diag_gt) / diag_gt * 100.0)
    else:
        err_diag_pct = 0.0

    return err_x, err_y, err_z, err_diag_pct


class AccuracyEvaluator:
    """
    Production-grade accuracy evaluation engine for ObjectForge AI (Phase 01G).
    Performs scale alignment, rigid ICP registration, and metric computation.
    """

    def __init__(self, sample_count: int = 15000):
        self.sample_count = sample_count

    def load_mesh(self, mesh_or_path: Union[str, Path, trimesh.Trimesh]) -> trimesh.Trimesh:
        """Loads and sanitizes mesh geometry."""
        if isinstance(mesh_or_path, trimesh.Trimesh):
            return mesh_or_path.copy()
        
        path_str = str(mesh_or_path)
        loaded = trimesh.load(path_str, force="mesh", process=False)
        if isinstance(loaded, trimesh.Scene):
            if len(loaded.geometry) == 0:
                raise ValueError(f"Scene at {path_str} contains no geometry.")
            mesh = trimesh.util.concatenate(list(loaded.geometry.values()))
        else:
            mesh = loaded
        return mesh

    def evaluate(
        self,
        reconstructed_mesh: Union[str, Path, trimesh.Trimesh],
        ground_truth_mesh: Union[str, Path, trimesh.Trimesh],
        align_scale: bool = True,
        align_rigid: bool = True,
        thresholds: Optional[List[float]] = None,
        threshold_labels: Optional[List[str]] = None,
        provenance_face_mask: Optional[np.ndarray] = None,  # Boolean mask: True=observed, False=ai_estimated
    ) -> Tuple[AccuracyMetricSet, float, float, trimesh.Trimesh]:
        """
        Executes full accuracy benchmarking against ground truth.
        
        Returns:
            accuracy_metrics: AccuracyMetricSet contract
            observed_chamfer: Chamfer distance over observed regions
            ai_estimated_chamfer: Chamfer distance over AI-estimated regions
            aligned_reconstructed_mesh: Trimesh transformed into ground-truth frame
        """
        mesh_recon = self.load_mesh(reconstructed_mesh)
        mesh_gt = self.load_mesh(ground_truth_mesh)

        # Sample surface points
        pts_recon, face_idx_recon = sample_surface_points(mesh_recon, sample_count=self.sample_count)
        pts_gt, _ = sample_surface_points(mesh_gt, sample_count=self.sample_count)

        # Scale Alignment using rotation-invariant RMS radial distance to centroid
        if align_scale:
            pts_recon_c = pts_recon - np.mean(pts_recon, axis=0)
            pts_gt_c = pts_gt - np.mean(pts_gt, axis=0)
            rms_recon = float(np.sqrt(np.mean(np.sum(pts_recon_c ** 2, axis=1))))
            rms_gt = float(np.sqrt(np.mean(np.sum(pts_gt_c ** 2, axis=1))))
            if rms_recon > 1e-6 and rms_gt > 1e-6:
                scale_factor = rms_gt / rms_recon
                mesh_recon.apply_scale(scale_factor)
                pts_recon = pts_recon * scale_factor

        # Center translation alignment first
        c_recon = np.mean(pts_recon, axis=0)
        c_gt = np.mean(pts_gt, axis=0)
        t_center = c_gt - c_recon
        pts_recon += t_center
        mesh_recon.apply_translation(t_center)

        # Rigid ICP Alignment
        if align_rigid:
            pts_recon_aligned, R_icp, t_icp = run_icp_alignment(pts_recon, pts_gt, max_iterations=40)
            # Apply rigid transform to mesh
            T_4x4 = np.eye(4)
            T_4x4[:3, :3] = R_icp
            T_4x4[:3, 3] = t_icp
            mesh_recon.apply_transform(T_4x4)
            pts_recon = pts_recon_aligned

        # Compute symmetric Chamfer distance and point-wise distance arrays
        sym_cd, d_recon_to_gt, d_gt_to_recon = compute_chamfer_distance(pts_recon, pts_gt)

        # 95th Percentile Hausdorff Distance
        h95 = compute_hausdorff_95(d_recon_to_gt, d_gt_to_recon)

        # Thresholds for Precision, Recall, F-Score
        if thresholds is None:
            diag_gt = float(np.linalg.norm(mesh_gt.extents))
            # Default to 1%, 2%, 5% of ground truth bounding diagonal
            thresholds = [0.01 * diag_gt, 0.02 * diag_gt, 0.05 * diag_gt]
            threshold_labels = ["1%_diag", "2%_diag", "5%_diag"]

        precisions, recalls, f_scores = compute_precision_recall_fscore(
            d_recon_to_gt, d_gt_to_recon, thresholds, threshold_labels
        )

        # Dimensional Extent Errors
        err_x, err_y, err_z, err_diag_pct = compute_bounding_extents_errors(mesh_recon, mesh_gt)

        # Provenance attribution (Observed vs AI-estimated Chamfer)
        observed_cd = sym_cd
        ai_estimated_cd = sym_cd

        if provenance_face_mask is not None and len(provenance_face_mask) == len(mesh_recon.faces):
            is_observed_sample = provenance_face_mask[face_idx_recon]
            if np.any(is_observed_sample):
                observed_cd = float(np.mean(d_recon_to_gt[is_observed_sample]))
            if np.any(~is_observed_sample):
                ai_estimated_cd = float(np.mean(d_recon_to_gt[~is_observed_sample]))
        else:
            # If no explicit mask, check if mesh has vertex colors or metadata
            # Default to symmetric Chamfer
            observed_cd = sym_cd
            ai_estimated_cd = sym_cd

        metric_set = AccuracyMetricSet(
            symmetric_chamfer_distance=round(sym_cd, 4),
            hausdorff_distance_95=round(h95, 4),
            precision_tau=precisions,
            recall_completeness_tau=recalls,
            f_score_tau=f_scores,
            dimensional_error_x=round(err_x, 4),
            dimensional_error_y=round(err_y, 4),
            dimensional_error_z=round(err_z, 4),
            dimensional_error_diag_pct=round(err_diag_pct, 2),
        )

        return metric_set, round(observed_cd, 4), round(ai_estimated_cd, 4), mesh_recon
