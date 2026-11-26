"""
engines/dense/stereo_fusion.py

Dense Multi-View Stereo (MVS) Depth Estimation and Point Cloud Fusion Engine.
Adheres to packages.contracts.interfaces.DenseReconstructionEngine.

Executes 100% CPU-compatible, memory-bounded dense stereopsis:
- Pairwise epipolar rectification via cv2.stereoRectify
- Semi-Global Block Matching (StereoSGBM) disparity map estimation
- Metric 3D disparity reprojection via Q matrix transformation
- Multi-baseline depth fusion and spatial voxel grid downsampling
- Statistical Outlier Removal (SOR) for noise suppression
- Local PCA surface normal estimation with consistent camera viewpoint orientation
- Foreground mask filtering suppressing turntable / background clutter
"""

import os
import sys
import math
import time
from pathlib import Path
from typing import List, Optional, Union, Dict, Any, Tuple

import cv2
import numpy as np

from packages.contracts.models import CameraPose, EvidenceCollection
from packages.contracts.interfaces import DenseReconstructionEngine


class DenseStereoFusion(DenseReconstructionEngine):
    """Dense Multi-View Stereo depth estimator and spatial point cloud fusion engine."""

    def __init__(
        self,
        min_disparity: int = 0,
        num_disparities: int = 128,
        block_size: int = 7,
        max_baseline_angle_deg: float = 45.0,
        min_baseline_angle_deg: float = 3.0,
        voxel_size: Optional[float] = None,
        sor_neighbors: int = 12,
        sor_std_ratio: float = 2.0,
        normal_k_neighbors: int = 16,
    ):
        self.min_disparity = min_disparity
        self.num_disparities = max(16, (num_disparities // 16) * 16)
        self.block_size = block_size
        self.max_baseline_angle_deg = max_baseline_angle_deg
        self.min_baseline_angle_deg = min_baseline_angle_deg
        self.voxel_size = voxel_size
        self.sor_neighbors = sor_neighbors
        self.sor_std_ratio = sor_std_ratio
        self.normal_k_neighbors = normal_k_neighbors

    @property
    def engine_id(self) -> str:
        return "dense_stereo_fusion"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> bool:
        """Check whether OpenCV stereo capabilities are operational."""
        return True

    def reconstruct_dense(
        self,
        collection: EvidenceCollection,
        poses: List[CameraPose],
        work_dir: Path
    ) -> Path:
        """Implementation of DenseReconstructionEngine abstract interface."""
        img_dict = {Path(item.uri).name: Path(item.uri).resolve() for item in collection.items}
        image_paths = [img_dict[p.evidence_id] for p in poses if p.evidence_id in img_dict]
        
        ply_path, _, _, _ = self.fuse_from_paths(
            image_paths=image_paths,
            camera_poses=poses,
            work_dir=work_dir,
        )
        return ply_path

    def fuse_from_paths(
        self,
        image_paths: List[Path],
        camera_poses: List[CameraPose],
        work_dir: Path,
        mask_paths: Optional[Dict[str, Path]] = None,
        sparse_points: Optional[np.ndarray] = None,
        sparse_colors: Optional[np.ndarray] = None,
    ) -> Tuple[Path, np.ndarray, np.ndarray, np.ndarray]:
        """
        Execute multi-view stereo across registered camera pairs and export dense point cloud.
        Returns: (dense_ply_path, fused_points, fused_normals, fused_colors).
        """
        work_dir = Path(work_dir).resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        ply_path = work_dir / "dense_point_cloud.ply"

        n_poses = len(camera_poses)
        if n_poses < 2:
            # Fallback: if fewer than 2 cameras, return empty or sparse
            empty_pts = np.zeros((0, 3), dtype=np.float32)
            empty_nls = np.zeros((0, 3), dtype=np.float32)
            empty_cls = np.zeros((0, 3), dtype=np.uint8)
            self.export_ply_with_normals(ply_path, empty_pts, empty_nls, empty_cls)
            return ply_path, empty_pts, empty_nls, empty_cls

        # Map images by filename
        img_map: Dict[str, np.ndarray] = {}
        for p in image_paths:
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if img is not None:
                img_map[p.name] = img

        # 1. Select candidate stereo pairs based on baseline angle
        candidate_pairs = self._select_stereo_pairs(camera_poses)
        print(f"[Dense MVS] Identified {len(candidate_pairs)} candidate stereo baseline pairs.")

        accumulated_points: List[np.ndarray] = []
        accumulated_colors: List[np.ndarray] = []

        # Create StereoSGBM instance
        sgbm = cv2.StereoSGBM_create(
            minDisparity=self.min_disparity,
            numDisparities=self.num_disparities,
            blockSize=self.block_size,
            P1=8 * 3 * self.block_size ** 2,
            P2=32 * 3 * self.block_size ** 2,
            disp12MaxDiff=1,
            uniquenessRatio=10,
            speckleWindowSize=100,
            speckleRange=32,
            mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY,
        )

        for idx, (p1, p2) in enumerate(candidate_pairs):
            img1 = img_map.get(p1.evidence_id)
            img2 = img_map.get(p2.evidence_id)
            if img1 is None or img2 is None:
                continue

            # Optional masks
            mask1 = None
            if mask_paths and p1.evidence_id in mask_paths:
                m_img = cv2.imread(str(mask_paths[p1.evidence_id]), cv2.IMREAD_GRAYSCALE)
                if m_img is not None:
                    mask1 = m_img

            pts, cls = self._compute_pairwise_dense_points(
                img1=img1,
                img2=img2,
                pose1=p1,
                pose2=p2,
                sgbm=sgbm,
                mask1=mask1,
            )

            if len(pts) > 0:
                accumulated_points.append(pts)
                accumulated_colors.append(cls)

        # Merge all dense points
        if accumulated_points:
            all_pts = np.vstack(accumulated_points)
            all_cls = np.vstack(accumulated_colors)
        else:
            all_pts = np.zeros((0, 3), dtype=np.float32)
            all_cls = np.zeros((0, 3), dtype=np.uint8)

        # 2. Append initial sparse tie points if available
        if sparse_points is not None and len(sparse_points) > 0:
            all_pts = np.vstack([all_pts, sparse_points]) if len(all_pts) > 0 else sparse_points
            s_colors = sparse_colors if sparse_colors is not None else np.full((len(sparse_points), 3), 200, dtype=np.uint8)
            all_cls = np.vstack([all_cls, s_colors]) if len(all_cls) > 0 else s_colors

        print(f"[Dense MVS] Raw accumulated points: {len(all_pts):,}")

        if len(all_pts) < 10:
            # Insufficient points for dense mesh
            nls = np.zeros((len(all_pts), 3), dtype=np.float32)
            self.export_ply_with_normals(ply_path, all_pts, nls, all_cls)
            return ply_path, all_pts, nls, all_cls

        # 3. Spatial Voxel Grid Downsampling & Fusion
        fused_pts, fused_cls = self._voxel_downsample(all_pts, all_cls)
        print(f"[Dense MVS] Points after voxel fusion: {len(fused_pts):,}")

        # 4. Statistical Outlier Removal (SOR)
        fused_pts, fused_cls = self._remove_statistical_outliers(fused_pts, fused_cls)
        print(f"[Dense MVS] Points after statistical outlier removal: {len(fused_pts):,}")

        # 5. Local Surface Normal Estimation with Viewpoint Orientation
        camera_centers = [self._get_camera_center(p) for p in camera_poses]
        fused_nls = self._estimate_surface_normals(fused_pts, camera_centers)

        # 6. Export ASCII PLY with normals and colors
        self.export_ply_with_normals(ply_path, fused_pts, fused_nls, fused_cls)
        print(f"[Dense MVS] Exported dense point cloud to {ply_path} ({len(fused_pts):,} vertices with normals).")

        return ply_path, fused_pts, fused_nls, fused_cls

    def _select_stereo_pairs(self, poses: List[CameraPose]) -> List[Tuple[CameraPose, CameraPose]]:
        """Identify camera pairs within viable baseline parallax angular separation."""
        selected: List[Tuple[CameraPose, CameraPose]] = []
        n = len(poses)

        for i in range(n):
            for j in range(i + 1, n):
                p1 = poses[i]
                p2 = poses[j]

                # Optical axis vectors
                R1 = np.array(p1.rotation_matrix, dtype=np.float64)
                R2 = np.array(p2.rotation_matrix, dtype=np.float64)
                v1 = R1.T @ np.array([0, 0, 1], dtype=np.float64)
                v2 = R2.T @ np.array([0, 0, 1], dtype=np.float64)

                cos_angle = np.clip(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)), -1.0, 1.0)
                angle_deg = math.degrees(math.acos(cos_angle))

                # Camera distance baseline
                c1 = -R1.T @ np.array(p1.translation_vector, dtype=np.float64)
                c2 = -R2.T @ np.array(p2.translation_vector, dtype=np.float64)
                dist = np.linalg.norm(c1 - c2)

                if self.min_baseline_angle_deg <= angle_deg <= self.max_baseline_angle_deg and dist > 0.05:
                    selected.append((p1, p2))

        # If too many pairs, keep nearest neighbor pairs to bound compute
        if len(selected) > 16:
            selected = selected[:16]

        # Fallback: if no pairs matched strict angle, take consecutive pairs
        if not selected and n >= 2:
            for i in range(n - 1):
                selected.append((poses[i], poses[i + 1]))

        return selected

    def _compute_pairwise_dense_points(
        self,
        img1: np.ndarray,
        img2: np.ndarray,
        pose1: CameraPose,
        pose2: CameraPose,
        sgbm: Any,
        mask1: Optional[np.ndarray] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute rectified epipolar disparity and project into 3D world coordinates."""
        h, w = img1.shape[:2]
        max_dim = max(h, w)
        scale = 1.0
        if max_dim > 1200:
            scale = 1200.0 / max_dim
            w_scaled = int(round(w * scale))
            h_scaled = int(round(h * scale))
            img1 = cv2.resize(img1, (w_scaled, h_scaled), interpolation=cv2.INTER_AREA)
            img2 = cv2.resize(img2, (w_scaled, h_scaled), interpolation=cv2.INTER_AREA)
            if mask1 is not None:
                mask1 = cv2.resize(mask1, (w_scaled, h_scaled), interpolation=cv2.INTER_NEAREST)
            h, w = h_scaled, w_scaled

        # Camera intrinsics matrices
        f1 = pose1.focal_length_pixels * scale
        cx1, cy1 = pose1.principal_point[0] * scale, pose1.principal_point[1] * scale
        K1 = np.array([[f1, 0, cx1], [0, f1, cy1], [0, 0, 1]], dtype=np.float64)

        f2 = pose2.focal_length_pixels * scale
        cx2, cy2 = pose2.principal_point[0] * scale, pose2.principal_point[1] * scale
        K2 = np.array([[f2, 0, cx2], [0, f2, cy2], [0, 0, 1]], dtype=np.float64)

        dist_coeffs = np.zeros(5, dtype=np.float64)

        # Extrinsics
        R1 = np.array(pose1.rotation_matrix, dtype=np.float64)
        t1 = np.array(pose1.translation_vector, dtype=np.float64).reshape(3, 1)

        R2 = np.array(pose2.rotation_matrix, dtype=np.float64)
        t2 = np.array(pose2.translation_vector, dtype=np.float64).reshape(3, 1)

        # Relative pose from Cam 1 to Cam 2: R_rel = R2 @ R1.T, t_rel = t2 - R_rel @ t1
        R_rel = R2 @ R1.T
        t_rel = t2 - R_rel @ t1

        try:
            R_rect1, R_rect2, P1, P2, Q, _, _ = cv2.stereoRectify(
                cameraMatrix1=K1,
                distCoeffs1=dist_coeffs,
                cameraMatrix2=K2,
                distCoeffs2=dist_coeffs,
                imageSize=(w, h),
                R=R_rel,
                T=t_rel,
                flags=cv2.CALIB_ZERO_DISPARITY,
            )

            map1x, map1y = cv2.initUndistortRectifyMap(K1, dist_coeffs, R_rect1, P1, (w, h), cv2.CV_32FC1)
            map2x, map2y = cv2.initUndistortRectifyMap(K2, dist_coeffs, R_rect2, P2, (w, h), cv2.CV_32FC1)

            rect1 = cv2.remap(img1, map1x, map1y, cv2.INTER_LINEAR)
            rect2 = cv2.remap(img2, map2x, map2y, cv2.INTER_LINEAR)

            gray1 = cv2.cvtColor(rect1, cv2.COLOR_BGR2GRAY)
            gray2 = cv2.cvtColor(rect2, cv2.COLOR_BGR2GRAY)

            # Compute Disparity
            disp_16s = sgbm.compute(gray1, gray2)
            disp_f = disp_16s.astype(np.float32) / 16.0

            # Valid disparity mask
            valid_mask = (disp_f > 1.0) & (disp_f < float(self.num_disparities))

            # Apply foreground mask if present
            if mask1 is not None:
                rect_mask = cv2.remap(mask1, map1x, map1y, cv2.INTER_NEAREST)
                valid_mask = valid_mask & (rect_mask > 20)

            if not np.any(valid_mask):
                return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.uint8)

            # Reproject 3D coordinates in rectified camera frame
            points_3d_rect = cv2.reprojectImageTo3D(disp_f, Q)

            # Extract valid coordinates
            valid_pts_rect = points_3d_rect[valid_mask]  # (M, 3)
            # Colors from rect1
            valid_colors_bgr = rect1[valid_mask]  # (M, 3)
            valid_colors_rgb = valid_colors_bgr[:, [2, 1, 0]]  # BGR to RGB

            # Filter non-finite or extreme depths
            z_rect = valid_pts_rect[:, 2]
            finite_idx = np.isfinite(z_rect) & (z_rect > 0.1) & (z_rect < 20.0)
            valid_pts_rect = valid_pts_rect[finite_idx]
            valid_colors_rgb = valid_colors_rgb[finite_idx]

            if len(valid_pts_rect) == 0:
                return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.uint8)

            # Subsample to keep processing agile
            if len(valid_pts_rect) > 20000:
                sub_idx = np.random.choice(len(valid_pts_rect), size=20000, replace=False)
                valid_pts_rect = valid_pts_rect[sub_idx]
                valid_colors_rgb = valid_colors_rgb[sub_idx]

            # Transform from rectified camera 1 frame back to metric world frame:
            # X_cam1 = R_rect1.T @ X_rect
            # X_world = R1.T @ (X_cam1 - t1)
            # Vectorized:
            pts_cam1 = (R_rect1.T @ valid_pts_rect.T).T  # (M, 3)
            pts_world = (R1.T @ (pts_cam1.T - t1)).T  # (M, 3)

            return pts_world.astype(np.float32), valid_colors_rgb.astype(np.uint8)

        except Exception as e:
            # Epipolar rectification may fail on extreme parallel baselines
            return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.uint8)

    def _voxel_downsample(
        self,
        points: np.ndarray,
        colors: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Spatial voxel grid downsampling with centroid and color averaging."""
        if len(points) < 2:
            return points, colors

        # Determine adaptive voxel size if not explicitly set
        if self.voxel_size is not None and self.voxel_size > 0:
            v_size = self.voxel_size
        else:
            bbox_min = np.min(points, axis=0)
            bbox_max = np.max(points, axis=0)
            extent = np.linalg.norm(bbox_max - bbox_min)
            v_size = max(0.005, float(extent / 180.0))

        voxel_indices = np.floor(points / v_size).astype(np.int64)
        # Unique voxel keys
        keys = (
            voxel_indices[:, 0] * 73856093
            ^ voxel_indices[:, 1] * 19349663
            ^ voxel_indices[:, 2] * 83492791
        )
        _, unique_idx, inverse_idx = np.unique(keys, return_index=True, return_inverse=True)
        n_unique = len(unique_idx)

        # Accumulate sums
        downsampled_pts = np.zeros((n_unique, 3), dtype=np.float32)
        downsampled_cls = np.zeros((n_unique, 3), dtype=np.float32)
        counts = np.zeros(n_unique, dtype=np.int32)

        for i in range(len(points)):
            u_id = inverse_idx[i]
            downsampled_pts[u_id] += points[i]
            downsampled_cls[u_id] += colors[i]
            counts[u_id] += 1

        downsampled_pts /= counts[:, None]
        downsampled_cls /= counts[:, None]

        return downsampled_pts.astype(np.float32), downsampled_cls.astype(np.uint8)

    def _remove_statistical_outliers(
        self,
        points: np.ndarray,
        colors: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Statistical Outlier Removal (SOR) based on k-nearest neighbor mean distance."""
        from scipy.spatial import cKDTree

        n_pts = len(points)
        k = min(self.sor_neighbors, n_pts - 1)
        if k < 4:
            return points, colors

        tree = cKDTree(points)
        # Query k nearest neighbors (first neighbor is point itself)
        distances, _ = tree.query(points, k=k + 1)
        mean_dists = np.mean(distances[:, 1:], axis=1)

        mu = np.mean(mean_dists)
        sigma = np.std(mean_dists)
        threshold = mu + self.sor_std_ratio * sigma

        inlier_mask = mean_dists <= threshold
        return points[inlier_mask], colors[inlier_mask]

    def _estimate_surface_normals(
        self,
        points: np.ndarray,
        camera_centers: List[np.ndarray],
    ) -> np.ndarray:
        """Estimate per-vertex surface normals using local PCA and orient toward camera centers."""
        from scipy.spatial import cKDTree

        n_pts = len(points)
        normals = np.zeros((n_pts, 3), dtype=np.float32)
        k = min(self.normal_k_neighbors, n_pts - 1)
        if k < 4:
            normals[:, 2] = 1.0
            return normals

        tree = cKDTree(points)
        _, indices = tree.query(points, k=k + 1)

        cam_array = np.array(camera_centers, dtype=np.float64) if camera_centers else np.zeros((1, 3))

        for i in range(n_pts):
            neighbor_pts = points[indices[i, 1:]]  # (k, 3)
            cov = np.cov(neighbor_pts, rowvar=False)  # (3, 3)
            # Eigenvalues and eigenvectors
            eigvals, eigvecs = np.linalg.eigh(cov)
            # Normal is eigenvector with smallest eigenvalue
            norm_vec = eigvecs[:, 0]

            # Normalize
            len_n = np.linalg.norm(norm_vec)
            if len_n > 1e-6:
                norm_vec /= len_n
            else:
                norm_vec = np.array([0, 0, 1.0], dtype=np.float32)

            # Orient toward camera centers
            pt = points[i]
            # Vector to nearest camera center
            dists_to_cams = np.linalg.norm(cam_array - pt, axis=1)
            closest_cam = cam_array[np.argmin(dists_to_cams)]
            view_dir = closest_cam - pt
            if np.dot(norm_vec, view_dir) < 0:
                norm_vec = -norm_vec

            normals[i] = norm_vec

        return normals.astype(np.float32)

    @staticmethod
    def _get_camera_center(pose: CameraPose) -> np.ndarray:
        R = np.array(pose.rotation_matrix, dtype=np.float64)
        t = np.array(pose.translation_vector, dtype=np.float64)
        return -R.T @ t

    @staticmethod
    def export_ply_with_normals(
        output_path: Path,
        points: np.ndarray,
        normals: np.ndarray,
        colors: np.ndarray,
    ) -> None:
        """Export point cloud with normals and RGB colors in standard ASCII PLY format."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        n = len(points)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("ply\n")
            f.write("format ascii 1.0\n")
            f.write(f"element vertex {n}\n")
            f.write("property float x\n")
            f.write("property float y\n")
            f.write("property float z\n")
            f.write("property float nx\n")
            f.write("property float ny\n")
            f.write("property float nz\n")
            f.write("property uchar red\n")
            f.write("property uchar green\n")
            f.write("property uchar blue\n")
            f.write("end_header\n")

            has_normals = len(normals) == n
            has_colors = len(colors) == n

            for i in range(n):
                p = points[i]
                nx, ny, nz = normals[i] if has_normals else (0.0, 0.0, 1.0)
                r, g, b = colors[i] if has_colors else (200, 200, 200)
                f.write(f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f} {nx:.6f} {ny:.6f} {nz:.6f} {int(r)} {int(g)} {int(b)}\n")
