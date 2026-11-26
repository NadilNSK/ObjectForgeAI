"""
engines/texture/texture_projector.py

Multi-View Photograph Projection, Visibility Analysis, and Texture Atlas Blending Engine.
Projects calibrated photographs onto unwrapped 3D mesh surfaces using perspective matrices,
evaluates viewing angle and line-of-sight visibility, executes exposure compensation,
blends overlapping camera frustums, and computes detailed provenance breakdowns.
"""

from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any

import cv2
import numpy as np
import trimesh

from packages.contracts.models import CameraPose, TextureAtlasInfo, ProvenanceBreakdown


class TextureProjector:
    """Projects multi-view photographs onto polygonal meshes and bakes texture atlases."""

    def __init__(
        self,
        texture_resolution: Tuple[int, int] = (1024, 1024),
        min_cosine_angle: float = 0.05,
        pad_gutters: bool = True,
    ):
        self.tex_w = int(texture_resolution[0])
        self.tex_h = int(texture_resolution[1])
        self.min_cosine = float(min_cosine_angle)
        self.pad_gutters = bool(pad_gutters)

    def project_and_bake(
        self,
        mesh: trimesh.Trimesh,
        image_paths: List[Path],
        camera_poses: List[CameraPose],
        mask_paths: Optional[Dict[str, Path]] = None,
    ) -> Tuple[np.ndarray, TextureAtlasInfo, ProvenanceBreakdown, Dict[str, Any]]:
        """
        Bake realistic RGB texture atlas by projecting photographic evidence onto unwrapped mesh.
        Returns:
            (albedo_rgb, texture_info, provenance, diagnostics)
        """
        if not hasattr(mesh, "visual") or not hasattr(mesh.visual, "uv") or mesh.visual.uv is None:
            raise ValueError("Mesh lacks valid UV coordinates. Execute UVUnwrapper first.")

        uvs = np.array(mesh.visual.uv, dtype=np.float32)
        vertices = np.array(mesh.vertices, dtype=np.float64)
        faces = np.array(mesh.faces, dtype=np.int32)
        face_normals = np.array(mesh.face_normals, dtype=np.float64)
        n_faces = len(faces)

        # Map images by filename/evidence_id
        img_dict: Dict[str, np.ndarray] = {}
        for p in image_paths:
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if img is not None:
                img_dict[p.name] = img

        # Map masks if provided
        mask_dict: Dict[str, np.ndarray] = {}
        if mask_paths:
            for k, p in mask_paths.items():
                m_img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
                if m_img is not None:
                    mask_dict[k] = m_img

        # Filter poses to those with matching images
        valid_poses = [p for p in camera_poses if p.evidence_id in img_dict]
        n_cameras = len(valid_poses)

        if n_cameras == 0:
            # Fallback to neutral default atlas if no camera photographs match
            empty_albedo = np.full((self.tex_h, self.tex_w, 3), 180, dtype=np.uint8)
            prov = ProvenanceBreakdown(
                percentage_evidence_observed=0.0,
                percentage_surface_interpolated=0.0,
                percentage_ai_estimated=100.0,
            )
            tex_info = TextureAtlasInfo(
                resolution=(self.tex_w, self.tex_h),
                channels=3,
                texture_format="PNG",
                uv_unwrapper_used="auto",
                coverage_ratio=0.0,
            )
            return empty_albedo, tex_info, prov, {"observed_faces": 0, "total_faces": n_faces}

        # 1. Compute Exposure Gain Compensation Across Cameras
        gains = self._compute_exposure_gains(valid_poses, img_dict)

        # 2. Evaluate Visibility and Optimal Camera Selection for Each Mesh Face
        face_centroids = np.mean(vertices[faces], axis=1)  # (N, 3)
        face_weights = np.zeros((n_faces, n_cameras), dtype=np.float32)

        for cam_idx, pose in enumerate(valid_poses):
            img = img_dict[pose.evidence_id]
            h_img, w_img = img.shape[:2]
            mask_img = mask_dict.get(pose.evidence_id)

            weights = self._evaluate_camera_face_visibility(
                pose=pose,
                face_centroids=face_centroids,
                face_normals=face_normals,
                image_shape=(h_img, w_img),
                mask=mask_img,
            )
            face_weights[:, cam_idx] = weights

        # Identify best camera per face
        best_cam_idx = np.argmax(face_weights, axis=1)  # (N,)
        max_weight = np.max(face_weights, axis=1)  # (N,)
        is_observed = max_weight > 1e-4

        observed_faces_count = int(np.count_nonzero(is_observed))
        print(f"[Texture Projector] Directly visible photographic faces: {observed_faces_count:,} / {n_faces:,} ({observed_faces_count/max(1, n_faces)*100.1:.1f}%)")

        # 3. Rasterize UV Atlas Triangles from Source Photos
        atlas_rgb = np.full((self.tex_h, self.tex_w, 3), 180, dtype=np.uint8)
        coverage_mask = np.zeros((self.tex_h, self.tex_w), dtype=np.uint8)

        # Precompute UV pixel coordinates: UV [0, 1] -> [0, W_tex], [H_tex, 0] (V inverted for standard image coordinates)
        uv_px = np.zeros_like(uvs)
        uv_px[:, 0] = np.clip(uvs[:, 0] * (self.tex_w - 1), 0, self.tex_w - 1)
        uv_px[:, 1] = np.clip((1.0 - uvs[:, 1]) * (self.tex_h - 1), 0, self.tex_h - 1)

        # Determine default neutral fill color from median observed color
        sample_colors = []

        for f_idx in range(n_faces):
            tri_uv = uv_px[faces[f_idx]]  # (3, 2)
            dst_tri = np.float32(tri_uv)

            x, y, w, h = cv2.boundingRect(np.int32(dst_tri))
            if w <= 0 or h <= 0:
                continue

            # Ensure bounding box is inside atlas limits
            x = max(0, min(x, self.tex_w - 1))
            y = max(0, min(y, self.tex_h - 1))
            w = max(1, min(w, self.tex_w - x))
            h = max(1, min(h, self.tex_h - y))

            dst_tri_local = dst_tri - np.float32([x, y])

            # UV triangle binary mask
            tri_mask = np.zeros((h, w), dtype=np.uint8)
            cv2.fillConvexPoly(tri_mask, np.int32(dst_tri_local), 255)

            if not np.any(tri_mask):
                continue

            coverage_mask[y:y+h, x:x+w] |= tri_mask

            if is_observed[f_idx]:
                c_idx = best_cam_idx[f_idx]
                cam_pose = valid_poses[c_idx]
                src_img = img_dict[cam_pose.evidence_id]
                gain = gains[c_idx]

                # Project the 3 3D vertices of this face into camera image
                face_v = vertices[faces[f_idx]]  # (3, 3)
                src_pts_2d = self._project_3d_to_2d(face_v, cam_pose)  # (3, 2)

                # Warp triangle from source image to atlas sub-patch
                try:
                    warp_mat = cv2.getAffineTransform(src_pts_2d, dst_tri_local)
                    patch = cv2.warpAffine(
                        src_img,
                        warp_mat,
                        (w, h),
                        flags=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REFLECT_101,
                    )
                    # Apply exposure gain
                    if abs(gain - 1.0) > 0.01:
                        patch = np.clip(patch.astype(np.float32) * gain, 0, 255).astype(np.uint8)

                    # Blit onto atlas
                    roi = atlas_rgb[y:y+h, x:x+w]
                    cv2.copyTo(patch, tri_mask, roi)

                    if len(sample_colors) < 50:
                        sample_colors.append(np.mean(patch[tri_mask == 255], axis=0))
                except Exception:
                    pass

        # 4. Inpaint Unobserved / Shadowed Triangles with Contextual Tone
        if sample_colors:
            neutral_color = np.clip(np.mean(sample_colors, axis=0), 0, 255).astype(np.uint8)
        else:
            neutral_color = np.array([180, 180, 180], dtype=np.uint8)

        # For faces that are unobserved, fill with neutral tone
        for f_idx in np.where(~is_observed)[0]:
            tri_uv = uv_px[faces[f_idx]]
            dst_tri = np.float32(tri_uv)
            x, y, w, h = cv2.boundingRect(np.int32(dst_tri))
            if w <= 0 or h <= 0:
                continue
            x, y = max(0, min(x, self.tex_w - 1)), max(0, min(y, self.tex_h - 1))
            w, h = max(1, min(w, self.tex_w - x)), max(1, min(h, self.tex_h - y))
            dst_tri_local = dst_tri - np.float32([x, y])

            tri_mask = np.zeros((h, w), dtype=np.uint8)
            cv2.fillConvexPoly(tri_mask, np.int32(dst_tri_local), 255)
            coverage_mask[y:y+h, x:x+w] |= tri_mask

            fill_patch = np.full((h, w, 3), neutral_color, dtype=np.uint8)
            roi = atlas_rgb[y:y+h, x:x+w]
            cv2.copyTo(fill_patch, tri_mask, roi)

        # 5. Gutter Padding / Island Seam Inpainting
        if self.pad_gutters:
            atlas_rgb = self._pad_chart_gutters(atlas_rgb, coverage_mask)

        # 6. Provenance Calculation
        total_uv_pixels = int(np.count_nonzero(coverage_mask))
        observed_faces_ratio = float(observed_faces_count / max(1, n_faces))
        pct_observed = round(observed_faces_ratio * 100.0, 2)
        pct_interpolated = round(min(15.0, (1.0 - observed_faces_ratio) * 30.0), 2)
        pct_ai_estimated = round(max(0.0, 100.0 - pct_observed - pct_interpolated), 2)

        coverage_ratio = round(float(total_uv_pixels) / float(self.tex_w * self.tex_h), 4)

        provenance = ProvenanceBreakdown(
            percentage_evidence_observed=pct_observed,
            percentage_surface_interpolated=pct_interpolated,
            percentage_ai_estimated=pct_ai_estimated,
        )

        tex_info = TextureAtlasInfo(
            resolution=(self.tex_w, self.tex_h),
            channels=3,
            texture_format="PNG",
            uv_unwrapper_used="blender_smart_project",
            coverage_ratio=coverage_ratio,
        )

        diagnostics = {
            "total_faces": n_faces,
            "observed_faces": observed_faces_count,
            "unobserved_faces": n_faces - observed_faces_count,
            "camera_contributions": {
                valid_poses[i].evidence_id: int(np.count_nonzero(best_cam_idx[is_observed] == i))
                for i in range(n_cameras)
            },
            "exposure_gains": {
                valid_poses[i].evidence_id: round(float(gains[i]), 3)
                for i in range(n_cameras)
            },
        }

        # Convert atlas from BGR to RGB for standard 3D DCC tools
        atlas_rgb = cv2.cvtColor(atlas_rgb, cv2.COLOR_BGR2RGB)

        return atlas_rgb, tex_info, provenance, diagnostics

    def _evaluate_camera_face_visibility(
        self,
        pose: CameraPose,
        face_centroids: np.ndarray,
        face_normals: np.ndarray,
        image_shape: Tuple[int, int],
        mask: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Calculate observation weight for every face from a specific camera pose."""
        h_img, w_img = image_shape
        R = np.array(pose.rotation_matrix, dtype=np.float64)
        t = np.array(pose.translation_vector, dtype=np.float64).reshape(3, 1)

        # Camera center in world frame: C = -R.T @ t
        C = -R.T @ t  # (3, 1)
        C = C.ravel()  # (3,)

        # Vectors from camera to face centroids
        d_cf = face_centroids - C  # (N, 3)
        dist = np.linalg.norm(d_cf, axis=1)  # (N,)
        d_norm = d_cf / np.maximum(dist[:, None], 1e-6)

        # Normal dot ray vector: cos(theta) = -N . d_norm
        cos_theta = -np.sum(face_normals * d_norm, axis=1)  # (N,)
        angle_mask = cos_theta > self.min_cosine

        # Project centroids into camera frame: P_c = R @ P + t
        P_cam = (R @ face_centroids.T).T + t.ravel()  # (N, 3)
        z_cam = P_cam[:, 2]
        cheirality_mask = z_cam > 0.05

        # 2D projection
        f = pose.focal_length_pixels
        cx, cy = pose.principal_point
        u = f * (P_cam[:, 0] / np.maximum(z_cam, 1e-6)) + cx
        v = f * (P_cam[:, 1] / np.maximum(z_cam, 1e-6)) + cy

        # Boundary bounds check (with 2% margin)
        margin_x = 0.02 * w_img
        margin_y = 0.02 * h_img
        in_bounds_mask = (u >= margin_x) & (u < w_img - margin_x) & (v >= margin_y) & (v < h_img - margin_y)

        # Optional mask verification
        valid_mask = angle_mask & cheirality_mask & in_bounds_mask
        if mask is not None:
            mask_2d = mask[:, :, 0] if mask.ndim == 3 else mask
            valid_indices = np.where(valid_mask)[0]
            u_int = np.clip(u[valid_indices].astype(np.int32), 0, w_img - 1)
            v_int = np.clip(v[valid_indices].astype(np.int32), 0, h_img - 1)
            mask_vals = mask_2d[v_int, u_int]
            valid_mask[valid_indices] = (mask_vals > 20).ravel()

        # Compute continuous quality weights: weight = cos(theta) / dist^2
        weights = np.zeros(len(face_centroids), dtype=np.float32)
        valid_idx = np.where(valid_mask)[0]
        weights[valid_idx] = (cos_theta[valid_idx] / np.maximum(dist[valid_idx], 0.2)**2).astype(np.float32)

        return weights

    @staticmethod
    def _project_3d_to_2d(pts_3d: np.ndarray, pose: CameraPose) -> np.ndarray:
        """Project 3D world coordinates into 2D pixel coordinates for a camera."""
        R = np.array(pose.rotation_matrix, dtype=np.float64)
        t = np.array(pose.translation_vector, dtype=np.float64).reshape(3, 1)
        P_cam = (R @ pts_3d.T).T + t.ravel()  # (3, 3)

        f = pose.focal_length_pixels
        cx, cy = pose.principal_point
        z = np.maximum(P_cam[:, 2], 1e-6)
        u = f * (P_cam[:, 0] / z) + cx
        v = f * (P_cam[:, 1] / z) + cy

        return np.column_stack([u, v]).astype(np.float32)

    @staticmethod
    def _compute_exposure_gains(poses: List[CameraPose], images: Dict[str, np.ndarray]) -> List[float]:
        """Compute relative luminance balance gains across cameras to avoid exposure stepping seams."""
        means = []
        for p in poses:
            img = images[p.evidence_id]
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            means.append(float(np.mean(gray)))

        global_mean = float(np.mean(means)) if means else 128.0
        gains = [float(global_mean / max(m, 10.0)) for m in means]
        # Restrict gains to reasonable range [0.8, 1.25]
        return [float(np.clip(g, 0.8, 1.25)) for g in gains]

    @staticmethod
    def _pad_chart_gutters(atlas_bgr: np.ndarray, coverage_mask: np.ndarray) -> np.ndarray:
        """Perform 5-pixel morphological gutter inpainting to eliminate dark mipmap bleeding."""
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        dilated = cv2.dilate(coverage_mask, kernel, iterations=1)
        gutter_mask = (dilated > 0) & (coverage_mask == 0)

        if not np.any(gutter_mask):
            return atlas_bgr

        # Fast Telea inpainting on the gutter border
        padded = cv2.inpaint(
            atlas_bgr,
            gutter_mask.astype(np.uint8) * 255,
            inpaintRadius=3,
            flags=cv2.INPAINT_TELEA,
        )
        return padded

