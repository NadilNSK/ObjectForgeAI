"""
engines/evidence/multi_image.py

Multi-Image Analysis and Preliminary Evidence Covisibility Graph Engine.
Performs exact SHA-256 duplicate detection, perceptual hash (dHash) near-duplicate detection,
real SIFT/ORB feature matching with RANSAC Fundamental Matrix geometric verification,
preliminary covisibility connectivity graph construction, connected component clustering,
lighting consistency auditing, and graph visualization plotting.
"""

import hashlib
import math
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Union, Any, Set
from collections import defaultdict, deque

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt

from packages.contracts.models import (
    PairwiseMatch,
    ConnectivityCluster,
    ConnectivityGraphReport,
    LightingConsistencyReport,
    MultiImageAnalysisReport,
)


class MultiImageAnalyzer:
    """Audits multi-view image collections for duplicates, covisibility connectivity, and lighting."""

    def __init__(
        self,
        near_duplicate_hamming_threshold: int = 4,
        min_inlier_matches: int = 15,
        min_inlier_ratio: float = 0.20,
        ransac_reproj_threshold: float = 3.0,
        max_features_per_image: int = 1000,
    ):
        self.near_duplicate_hamming_threshold = near_duplicate_hamming_threshold
        self.min_inlier_matches = min_inlier_matches
        self.min_inlier_ratio = min_inlier_ratio
        self.ransac_reproj_threshold = ransac_reproj_threshold
        self.max_features_per_image = max_features_per_image

        # Initialize feature detector (prefer SIFT, fallback to ORB)
        try:
            self.detector = cv2.SIFT_create(nfeatures=self.max_features_per_image)
            self.norm_type = cv2.NORM_L2
            self.detector_name = "SIFT"
        except Exception:
            self.detector = cv2.ORB_create(nfeatures=self.max_features_per_image)
            self.norm_type = cv2.NORM_HAMMING
            self.detector_name = "ORB"

    # -------------------------------------------------------------------------
    # 1. Exact & Near Duplicate Detection
    # -------------------------------------------------------------------------

    @staticmethod
    def compute_sha256(file_path: Union[str, Path]) -> str:
        """Compute SHA-256 digest of file content on disk."""
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def compute_dhash(image_gray: np.ndarray, hash_size: int = 8) -> int:
        """Compute difference hash (dHash) from grayscale image.
        Resizes to (hash_size + 1, hash_size) and computes horizontal gradient.
        """
        resized = cv2.resize(image_gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
        diff = resized[:, 1:] > resized[:, :-1]
        hash_val = 0
        for bit in diff.flatten():
            hash_val = (hash_val << 1) | int(bit)
        return hash_val

    @staticmethod
    def hamming_distance(h1: int, h2: int) -> int:
        """Calculate bitwise Hamming distance between two 64-bit integer hashes."""
        return bin(h1 ^ h2).count("1")

    def find_duplicates(
        self,
        image_paths: List[Union[str, Path]],
        image_grays: Optional[List[np.ndarray]] = None,
    ) -> Tuple[List[List[str]], List[Tuple[str, str, float]]]:
        """Detect exact SHA-256 duplicates and perceptual near-duplicates."""
        n = len(image_paths)
        str_paths = [str(Path(p).resolve()) for p in image_paths]

        # 1. Exact SHA-256
        sha_map: Dict[str, List[str]] = defaultdict(list)
        for p in str_paths:
            digest = self.compute_sha256(p)
            sha_map[digest].append(p)

        exact_groups: List[List[str]] = [group for group in sha_map.values() if len(group) > 1]

        # 2. Near duplicates via dHash
        near_pairs: List[Tuple[str, str, float]] = []
        dhashes: List[int] = []

        for i in range(n):
            if image_grays is not None and i < len(image_grays) and image_grays[i] is not None:
                gray = image_grays[i]
            else:
                img = cv2.imread(str_paths[i], cv2.IMREAD_GRAYSCALE)
                gray = img if img is not None else np.zeros((32, 32), dtype=np.uint8)
            dhashes.append(self.compute_dhash(gray))

        for i in range(n):
            for j in range(i + 1, n):
                dist = self.hamming_distance(dhashes[i], dhashes[j])
                if dist <= self.near_duplicate_hamming_threshold:
                    # Normalized similarity (0.0 distance -> 1.0 similarity)
                    sim = 1.0 - (dist / 64.0)
                    near_pairs.append((str_paths[i], str_paths[j], round(sim, 4)))

        return exact_groups, near_pairs

    # -------------------------------------------------------------------------
    # 2. Keypoint Matching & Geometric RANSAC Verification
    # -------------------------------------------------------------------------

    def extract_features(self, image_gray: np.ndarray) -> Tuple[List[cv2.KeyPoint], Optional[np.ndarray]]:
        """Extract keypoints and descriptors using SIFT/ORB."""
        kps, descs = self.detector.detectAndCompute(image_gray, None)
        return kps, descs

    def match_pair(
        self,
        id_a: str,
        kps_a: List[cv2.KeyPoint],
        descs_a: Optional[np.ndarray],
        id_b: str,
        kps_b: List[cv2.KeyPoint],
        descs_b: Optional[np.ndarray],
    ) -> PairwiseMatch:
        """Match descriptors with Lowe's ratio test and verify with RANSAC Fundamental Matrix."""
        if descs_a is None or descs_b is None or len(kps_a) < 8 or len(kps_b) < 8:
            return PairwiseMatch(
                image_a_id=id_a,
                image_b_id=id_b,
                raw_matches_count=0,
                inlier_matches_count=0,
                inlier_ratio=0.0,
                is_connected=False,
                geometric_verification_model="fundamental_matrix_ransac",
            )

        # Matcher
        matcher = cv2.BFMatcher(self.norm_type)
        try:
            knn_matches = matcher.knnMatch(descs_a, descs_b, k=2)
        except Exception:
            return PairwiseMatch(
                image_a_id=id_a,
                image_b_id=id_b,
                raw_matches_count=0,
                inlier_matches_count=0,
                inlier_ratio=0.0,
                is_connected=False,
                geometric_verification_model="fundamental_matrix_ransac",
            )

        # Lowe's ratio test (0.75)
        good_matches = []
        for match in knn_matches:
            if len(match) == 2:
                m, n = match
                if m.distance < 0.75 * n.distance:
                    good_matches.append(m)

        raw_count = len(good_matches)
        if raw_count < 8:
            return PairwiseMatch(
                image_a_id=id_a,
                image_b_id=id_b,
                raw_matches_count=raw_count,
                inlier_matches_count=0,
                inlier_ratio=0.0,
                is_connected=False,
                geometric_verification_model="fundamental_matrix_ransac",
            )

        # Coordinate arrays for RANSAC
        pts_a = np.float32([kps_a[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
        pts_b = np.float32([kps_b[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)

        inlier_count = 0
        inlier_ratio = 0.0
        try:
            F, mask = cv2.findFundamentalMat(
                pts_a,
                pts_b,
                cv2.FM_RANSAC,
                self.ransac_reproj_threshold,
                0.99,
            )
            if mask is not None:
                inlier_count = int(np.sum(mask == 1))
                inlier_ratio = float(inlier_count / raw_count) if raw_count > 0 else 0.0
        except Exception:
            pass

        is_connected = (inlier_count >= self.min_inlier_matches) and (inlier_ratio >= self.min_inlier_ratio)

        return PairwiseMatch(
            image_a_id=id_a,
            image_b_id=id_b,
            raw_matches_count=raw_count,
            inlier_matches_count=inlier_count,
            inlier_ratio=round(inlier_ratio, 4),
            is_connected=is_connected,
            geometric_verification_model="fundamental_matrix_ransac",
        )

    # -------------------------------------------------------------------------
    # 3. Covisibility Graph & Cluster Analysis
    # -------------------------------------------------------------------------

    def build_connectivity_graph(
        self,
        image_ids: List[str],
        pairwise_matches: List[PairwiseMatch],
    ) -> ConnectivityGraphReport:
        """Construct graph and identify connected components, largest component, and isolates."""
        n = len(image_ids)
        if n == 0:
            return ConnectivityGraphReport(
                total_images=0,
                connected_pairs_count=0,
                covisibility_density=0.0,
                clusters=[],
                largest_component_size=0,
                isolated_image_ids=[],
                has_multiple_clusters=False,
            )

        # Adjacency list
        adj: Dict[str, Set[str]] = {img_id: set() for img_id in image_ids}
        connected_edges = 0

        for match in pairwise_matches:
            if match.is_connected:
                adj[match.image_a_id].add(match.image_b_id)
                adj[match.image_b_id].add(match.image_a_id)
                connected_edges += 1

        # Connected components (BFS)
        visited: Set[str] = set()
        clusters_raw: List[List[str]] = []

        for img_id in image_ids:
            if img_id not in visited:
                comp: List[str] = []
                queue = deque([img_id])
                visited.add(img_id)
                while queue:
                    curr = queue.popleft()
                    comp.append(curr)
                    for neighbor in adj[curr]:
                        if neighbor not in visited:
                            visited.add(neighbor)
                            queue.append(neighbor)
                clusters_raw.append(comp)

        # Sort clusters by size descending
        clusters_raw.sort(key=lambda c: len(c), reverse=True)

        clusters: List[ConnectivityCluster] = []
        for c_idx, comp in enumerate(clusters_raw):
            clusters.append(
                ConnectivityCluster(
                    cluster_id=c_idx,
                    image_ids=comp,
                    is_largest_component=(c_idx == 0),
                )
            )

        largest_size = len(clusters_raw[0]) if clusters_raw else 0
        isolated_ids = [img_id for img_id in image_ids if len(adj[img_id]) == 0]

        # Covisibility density: 2 * E / (V * (V - 1))
        possible_edges = (n * (n - 1)) // 2
        density = (connected_edges / possible_edges) if possible_edges > 0 else 0.0

        has_multiple = (len(clusters_raw) > 1) or (largest_size < n)

        return ConnectivityGraphReport(
            total_images=n,
            connected_pairs_count=connected_edges,
            covisibility_density=round(density, 4),
            clusters=clusters,
            largest_component_size=largest_size,
            isolated_image_ids=isolated_ids,
            has_multiple_clusters=has_multiple,
        )

    # -------------------------------------------------------------------------
    # 4. Lighting Consistency Audit
    # -------------------------------------------------------------------------

    @staticmethod
    def audit_lighting(image_bgrs: List[np.ndarray], image_ids: List[str]) -> LightingConsistencyReport:
        """Audit multi-view photometric uniformity and identify lighting outlier frames."""
        if not image_bgrs or len(image_bgrs) == 0:
            return LightingConsistencyReport(
                mean_luminance_variance=0.0,
                color_temp_variance=0.0,
                is_consistent=True,
                outlier_image_ids=[],
            )

        luminances: List[float] = []
        color_ratios: List[float] = []

        for img in image_bgrs:
            if img is None or img.size == 0:
                luminances.append(128.0)
                color_ratios.append(1.0)
                continue

            # BGR channels
            b = float(np.mean(img[:, :, 0]))
            g = float(np.mean(img[:, :, 1]))
            r = float(np.mean(img[:, :, 2]))

            # Luminance: Y = 0.299R + 0.587G + 0.114B
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            luminances.append(lum)

            # R/B ratio as simple color temperature proxy
            ratio = (r + 1.0) / (b + 1.0)
            color_ratios.append(ratio)

        lum_arr = np.array(luminances)
        ratio_arr = np.array(color_ratios)

        lum_var = float(np.var(lum_arr))
        lum_std = float(np.std(lum_arr))
        lum_mean = float(np.mean(lum_arr))
        ratio_var = float(np.var(ratio_arr))

        # Outlier detection (> 2.0 standard deviations away, with min margin of 25 levels)
        outlier_ids: List[str] = []
        margin = max(25.0, 2.0 * lum_std)
        for idx, lum in enumerate(luminances):
            if abs(lum - lum_mean) > margin:
                outlier_ids.append(image_ids[idx])

        # Illumination is deemed consistent if std dev < 40 and no massive outliers
        is_consistent = (lum_std < 40.0) and (len(outlier_ids) <= max(1, len(image_ids) // 10))

        return LightingConsistencyReport(
            mean_luminance_variance=round(lum_var, 2),
            color_temp_variance=round(ratio_var, 4),
            is_consistent=is_consistent,
            outlier_image_ids=outlier_ids,
        )

    # -------------------------------------------------------------------------
    # 5. Full Multi-Image Composite Pipeline
    # -------------------------------------------------------------------------

    def analyze_collection(
        self,
        image_paths: List[Union[str, Path]],
        image_ids: Optional[List[str]] = None,
    ) -> Tuple[MultiImageAnalysisReport, List[PairwiseMatch]]:
        """Run full multi-image duplicate, feature matching, graph, and lighting pipeline."""
        n = len(image_paths)
        resolved_paths = [Path(p).resolve() for p in image_paths]
        ids = image_ids or [p.name for p in resolved_paths]

        # Load images
        bgr_images: List[np.ndarray] = []
        gray_images: List[np.ndarray] = []
        for p in resolved_paths:
            bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if bgr is None:
                bgr = np.zeros((100, 100, 3), dtype=np.uint8)
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            bgr_images.append(bgr)
            gray_images.append(gray)

        # 1. Duplicates
        exact_groups, near_pairs = self.find_duplicates(resolved_paths, gray_images)

        # 2. Keypoints & Descriptors
        kps_list = []
        descs_list = []
        for gray in gray_images:
            kps, descs = self.extract_features(gray)
            kps_list.append(kps)
            descs_list.append(descs)

        # 3. Pairwise Geometric Matching
        pairwise_matches: List[PairwiseMatch] = []
        for i in range(n):
            for j in range(i + 1, n):
                match = self.match_pair(
                    id_a=ids[i],
                    kps_a=kps_list[i],
                    descs_a=descs_list[i],
                    id_b=ids[j],
                    kps_b=kps_list[j],
                    descs_b=descs_list[j],
                )
                pairwise_matches.append(match)

        # 4. Connectivity Graph
        graph_report = self.build_connectivity_graph(ids, pairwise_matches)

        # 5. Lighting Consistency
        lighting_report = self.audit_lighting(bgr_images, ids)

        # Composite report
        multi_report = MultiImageAnalysisReport(
            total_images=n,
            exact_duplicates_count=sum(len(g) for g in exact_groups),
            exact_duplicate_groups=exact_groups,
            near_duplicates_count=len(near_pairs),
            near_duplicate_pairs=near_pairs,
            lighting_consistency=lighting_report,
            connectivity_graph=graph_report,
        )

        return multi_report, pairwise_matches

    # -------------------------------------------------------------------------
    # 6. Graph Visualization Plotting
    # -------------------------------------------------------------------------

    def plot_connectivity_graph(
        self,
        image_ids: List[str],
        pairwise_matches: List[PairwiseMatch],
        graph_report: ConnectivityGraphReport,
        output_path: Union[str, Path],
    ) -> Path:
        """Render and save a 2D covisibility connectivity graph image."""
        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)

        n = len(image_ids)
        if n == 0:
            # Empty fallback
            fig, ax = plt.subplots(figsize=(6, 4))
            ax.text(0.5, 0.5, "No images in collection", ha="center", va="center")
            plt.savefig(out, dpi=150)
            plt.close(fig)
            return out

        # Compute circular layout positions for deterministic, clean visualization
        pos: Dict[str, Tuple[float, float]] = {}
        for i, img_id in enumerate(image_ids):
            angle = 2.0 * math.pi * i / n
            pos[img_id] = (math.cos(angle), math.sin(angle))

        # Map each image ID to its cluster ID
        cluster_map: Dict[str, int] = {}
        for cluster in graph_report.clusters:
            for iid in cluster.image_ids:
                cluster_map[iid] = cluster.cluster_id

        # Color palette for clusters
        try:
            cmap = matplotlib.colormaps.get_cmap("tab10")
        except Exception:
            cmap = plt.cm.get_cmap("tab10")

        fig, ax = plt.subplots(figsize=(10, 8), facecolor="#1e1e1e")
        ax.set_facecolor("#121212")

        # 1. Draw Edges
        for m in pairwise_matches:
            if m.is_connected and m.image_a_id in pos and m.image_b_id in pos:
                p1 = pos[m.image_a_id]
                p2 = pos[m.image_b_id]
                # Alpha and width based on inlier ratio and inlier count
                alpha = min(0.9, max(0.25, m.inlier_ratio))
                width = min(3.5, max(1.0, m.inlier_matches_count / 25.0))
                ax.plot(
                    [p1[0], p2[0]],
                    [p1[1], p2[1]],
                    color="#4dabf7",
                    alpha=alpha,
                    linewidth=width,
                    zorder=1,
                )

        # 2. Draw Nodes
        for img_id, (x, y) in pos.items():
            cid = cluster_map.get(img_id, 0)
            is_isolated = img_id in graph_report.isolated_image_ids

            node_color = "#e03131" if is_isolated else cmap(cid)
            edge_color = "#ffffff" if not is_isolated else "#ffa8a8"

            ax.scatter(
                [x],
                [y],
                s=400,
                color=node_color,
                edgecolors=edge_color,
                linewidths=1.8,
                zorder=2,
            )
            # Label
            label = img_id.replace("images (", "").replace(")", "").replace(".jpg", "").replace(".png", "")
            if len(label) > 12:
                label = label[:9] + "..."
            ax.text(
                x,
                y,
                label,
                color="#ffffff",
                fontsize=8,
                ha="center",
                va="center",
                fontweight="bold",
                zorder=3,
            )

        # 3. Add Annotation Info Box
        summary_text = (
            f"ObjectForge AI — Covisibility Graph\n"
            f"Nodes (Images): {graph_report.total_images}\n"
            f"Verified Edges: {graph_report.connected_pairs_count}\n"
            f"Covisibility Density: {graph_report.covisibility_density * 100:.1f}%\n"
            f"Clusters: {len(graph_report.clusters)} | Largest: {graph_report.largest_component_size}\n"
            f"Isolated Images: {len(graph_report.isolated_image_ids)}"
        )
        ax.text(
            0.02,
            0.98,
            summary_text,
            transform=ax.transAxes,
            color="#f8f9fa",
            fontsize=9,
            verticalalignment="top",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#212529", edgecolor="#495057", alpha=0.9),
        )

        ax.set_xlim(-1.3, 1.3)
        ax.set_ylim(-1.3, 1.3)
        ax.axis("off")
        plt.tight_layout()
        plt.savefig(out, dpi=150, facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)

        return out
