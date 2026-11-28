"""
engines/vision/multi_object_disambiguator.py

Multi-Object Detection, Cluttered Scene Disambiguation, Instance Separation,
and Cross-View Association Engine for Phase 12.
Adheres strictly to AGENTS.md Rule 3 (Diverse Object Testing) and Rule 4 (Preserve Evidence).
"""

import os
import uuid
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

import cv2
import numpy as np

from packages.contracts.models import (
    DisambiguatedInstance,
    MultiObjectDisambiguationReport,
    ObjectCategory,
    ObjectDetection,
)
from engines.vision.open_vocabulary_detector import OpenVocabularyDetector
from engines.vision.model_manager import VisionModelManager

logger = logging.getLogger("ObjectForge.MultiObjectDisambiguator")


class MultiObjectDisambiguator:
    """
    Separates multiple physical objects in cluttered capture scenes,
    tracks instances across multiple viewpoints, and creates isolated evidence streams
    to prevent adjacent object mesh bleeding during 3D reconstruction.
    """

    def __init__(
        self,
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.device = device
        self.model_manager = model_manager or VisionModelManager(default_device=device)
        self.detector = OpenVocabularyDetector(self.model_manager, device=device)

    def extract_color_histogram(self, image_bgr: np.ndarray, bbox_norm: Tuple[float, float, float, float]) -> np.ndarray:
        """
        Extracts normalized 2D HSV color histogram from normalized bounding box crop.
        """
        h, w = image_bgr.shape[:2]
        ymin, xmin, ymax, xmax = bbox_norm
        y1, y2 = max(0, int(ymin * h)), min(h, int(ymax * h))
        x1, x2 = max(0, int(xmin * w)), min(w, int(xmax * w))

        if y2 <= y1 or x2 <= x1:
            return np.zeros((8, 8), dtype=np.float32)

        crop = image_bgr[y1:y2, x1:x2]
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [8, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        return hist

    def compute_iou(self, boxA: Tuple[float, float, float, float], boxB: Tuple[float, float, float, float]) -> float:
        """
        Computes Intersection-over-Union between two normalized bounding boxes.
        Coordinates: (ymin, xmin, ymax, xmax).
        """
        yA = max(boxA[0], boxB[0])
        xA = max(boxA[1], boxB[1])
        yB = min(boxA[2], boxB[2])
        xB = min(boxA[3], boxB[3])

        interArea = max(0.0, yB - yA) * max(0.0, xB - xA)
        boxAArea = max(1e-6, (boxA[2] - boxA[0]) * (boxA[3] - boxA[1]))
        boxBArea = max(1e-6, (boxB[2] - boxB[0]) * (boxB[3] - boxB[1]))

        iou = interArea / float(boxAArea + boxBArea - interArea)
        return float(iou)

    def detect_scene_instances(
        self,
        image_path: Path,
        confidence_threshold: float = 0.15,
        min_box_area: float = 0.015,
    ) -> List[Dict[str, Any]]:
        """
        Detects multiple distinct physical instances in a single photograph.
        Filters out redundant duplicates while preserving separate co-located objects.
        """
        image_path = Path(image_path)
        img_bgr = cv2.imread(str(image_path))
        if img_bgr is None:
            self.logger.warning(f"Unable to read image at {image_path}")
            return []

        # Run multi-query detection
        raw_detections = self.detector.detect_queries(
            image_path=image_path,
            confidence_threshold=confidence_threshold,
        )

        # Sort by confidence descending
        raw_detections.sort(key=lambda d: d.confidence, reverse=True)

        filtered_instances: List[Dict[str, Any]] = []

        for d in raw_detections:
            box = d.bounding_box_2d
            box_area = (box[2] - box[0]) * (box[3] - box[1])
            if box_area < min_box_area:
                continue

            # Check if this overlaps heavily with an already-kept box of the SAME label
            is_duplicate = False
            for kept in filtered_instances:
                iou = self.compute_iou(box, kept["bounding_box_2d"])
                if iou > 0.65 and d.label == kept["label"]:
                    is_duplicate = True
                    break

            if not is_duplicate:
                # Calculate spatial isolation from other kept boxes
                max_neighbor_iou = 0.0
                for kept in filtered_instances:
                    iou = self.compute_iou(box, kept["bounding_box_2d"])
                    if iou > max_neighbor_iou:
                        max_neighbor_iou = iou

                isolation_score = round(max(0.0, 1.0 - max_neighbor_iou), 2)
                hist = self.extract_color_histogram(img_bgr, box)

                filtered_instances.append({
                    "id": str(uuid.uuid4())[:8],
                    "label": d.label,
                    "category": getattr(d, "category", ObjectCategory.UNKNOWN),
                    "confidence": d.confidence,
                    "bounding_box_2d": box,
                    "isolation_score": isolation_score,
                    "histogram": hist,
                })

        return filtered_instances

    def associate_across_views(
        self,
        evidence_frames: List[Dict[str, Any]],
        project_id: str = "project-default",
    ) -> MultiObjectDisambiguationReport:
        """
        Associates detected instances across multiple viewpoints of the scene.
        
        Args:
            evidence_frames: List of dicts, each with:
                {"evidence_id": str, "image_path": Path, "instances": List[Dict]}
            project_id: Identifier of active project.
            
        Returns:
            MultiObjectDisambiguationReport with tracked persistent instances.
        """
        if not evidence_frames:
            return MultiObjectDisambiguationReport(
                id=str(uuid.uuid4()),
                project_id=project_id,
                total_instances_found=0,
                instances=[],
                scene_complexity="simple",
                cross_view_consistency_score=1.0,
            )

        # Track persistent global instances
        tracked_instances: List[Dict[str, Any]] = []

        for frame_idx, frame in enumerate(evidence_frames):
            e_id = frame["evidence_id"]
            frame_instances = frame.get("instances", [])

            for f_inst in frame_instances:
                label = f_inst["label"]
                bbox = f_inst["bounding_box_2d"]
                hist = f_inst.get("histogram")

                # Match against existing tracked instances
                best_match_idx = -1
                best_match_score = -1.0

                for t_idx, t_inst in enumerate(tracked_instances):
                    if t_inst["label"] != label:
                        continue

                    # Compare appearance histogram correlation
                    if hist is not None and t_inst.get("histogram") is not None:
                        sim = cv2.compareHist(hist, t_inst["histogram"], cv2.HISTCMP_CORREL)
                    else:
                        sim = 0.5

                    # Spatial proximity heuristic (between consecutive or near views)
                    last_bbox = list(t_inst["cross_view_bboxes"].values())[-1]
                    dist = np.sqrt(
                        (bbox[0] - last_bbox[0])**2 + (bbox[1] - last_bbox[1])**2
                    )
                    spatial_score = max(0.0, 1.0 - dist)

                    total_score = 0.6 * max(0.0, sim) + 0.4 * spatial_score
                    if total_score > 0.45 and total_score > best_match_score:
                        best_match_score = total_score
                        best_match_idx = t_idx

                if best_match_idx >= 0:
                    # Append to existing instance track
                    tracked_instances[best_match_idx]["evidence_ids"].append(e_id)
                    tracked_instances[best_match_idx]["cross_view_bboxes"][e_id] = bbox
                else:
                    # Initialize new global instance track
                    tracked_instances.append({
                        "instance_id": f"inst_{len(tracked_instances)+1:02d}_{label.replace(' ', '_')}",
                        "label": label,
                        "category": f_inst.get("category", ObjectCategory.UNKNOWN),
                        "bounding_box_2d": bbox,
                        "confidence": f_inst["confidence"],
                        "evidence_ids": [e_id],
                        "cross_view_bboxes": {e_id: bbox},
                        "spatial_isolation_score": f_inst.get("isolation_score", 1.0),
                        "histogram": hist,
                    })

        # Designate primary target (highest confidence & multi-view visibility)
        if tracked_instances:
            tracked_instances.sort(
                key=lambda x: (len(x["evidence_ids"]), x["confidence"]),
                reverse=True,
            )
            tracked_instances[0]["is_primary_target"] = True

        # Build contract models
        result_instances: List[DisambiguatedInstance] = []
        for ti in tracked_instances:
            result_instances.append(
                DisambiguatedInstance(
                    instance_id=ti["instance_id"],
                    label=ti["label"],
                    category=ti.get("category", ObjectCategory.UNKNOWN),
                    bounding_box_2d=ti["bounding_box_2d"],
                    confidence=ti["confidence"],
                    evidence_ids=ti["evidence_ids"],
                    cross_view_bboxes=ti["cross_view_bboxes"],
                    spatial_isolation_score=ti["spatial_isolation_score"],
                    is_primary_target=ti.get("is_primary_target", False),
                )
            )

        scene_complexity = (
            "severe_occlusion" if len(result_instances) >= 4 else
            "moderate_clutter" if len(result_instances) >= 2 else
            "isolated"
        )

        consistency = (
            sum(len(i.evidence_ids) for i in result_instances) / max(1, len(result_instances) * len(evidence_frames))
        ) if evidence_frames else 1.0

        return MultiObjectDisambiguationReport(
            id=str(uuid.uuid4()),
            project_id=project_id,
            total_instances_found=len(result_instances),
            instances=result_instances,
            scene_complexity=scene_complexity,
            cross_view_consistency_score=round(min(1.0, consistency), 2),
        )

    def extract_isolated_instance_mask(
        self,
        image_bgr: np.ndarray,
        bbox_norm: Tuple[float, float, float, float],
        max_pyramid_dim: int = 640,
    ) -> np.ndarray:
        """
        Creates an isolated foreground binary mask for a target bounding box,
        pruning adjacent background objects via GrabCut graph-cut segmentation.

        Uses a downsampled pyramid pre-segmentation stage (capping the longest axis
        at `max_pyramid_dim` pixels before running GrabCut, then upscaling with
        nearest-neighbor interpolation) to reduce high-resolution GrabCut latency.
        """
        h, w = image_bgr.shape[:2]
        if h == 0 or w == 0:
            return np.zeros((h, w), dtype=np.uint8)

        ymin, xmin, ymax, xmax = bbox_norm
        y1, y2 = max(0, int(ymin * h)), min(h, int(ymax * h))
        x1, x2 = max(0, int(xmin * w)), min(w, int(xmax * w))

        rect_w = x2 - x1
        rect_h = y2 - y1

        if rect_w < 5 or rect_h < 5:
            mask = np.zeros((h, w), dtype=np.uint8)
            if y2 > y1 and x2 > x1:
                mask[y1:y2, x1:x2] = 255
            return mask

        # Downsampled pyramid pre-segmentation when either image axis exceeds max_pyramid_dim
        max_side = max(h, w)
        needs_downsample = max_pyramid_dim > 0 and max_side > max_pyramid_dim
        if needs_downsample:
            scale = float(max_pyramid_dim) / float(max_side)
            work_w = max(1, int(round(w * scale)))
            work_h = max(1, int(round(h * scale)))
            work_img = cv2.resize(image_bgr, (work_w, work_h), interpolation=cv2.INTER_AREA)

            wy1 = max(0, int(ymin * work_h))
            wy2 = min(work_h, int(ymax * work_h))
            wx1 = max(0, int(xmin * work_w))
            wx2 = min(work_w, int(xmax * work_w))
            work_rw = wx2 - wx1
            work_rh = wy2 - wy1
        else:
            work_w, work_h = w, h
            work_img = image_bgr
            wx1, wy1, work_rw, work_rh = x1, y1, rect_w, rect_h

        if work_rw < 5 or work_rh < 5:
            mask = np.zeros((h, w), dtype=np.uint8)
            mask[y1:y2, x1:x2] = 255
            return mask

        # Run GrabCut inside bounding box on working resolution
        gc_mask = np.zeros((work_h, work_w), dtype=np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        rect = (wx1, wy1, work_rw, work_rh)

        try:
            cv2.grabCut(
                work_img,
                gc_mask,
                rect,
                bgd_model,
                fgd_model,
                iterCount=2,
                mode=cv2.GC_INIT_WITH_RECT,
            )
            work_mask = np.where((gc_mask == 2) | (gc_mask == 0), 0, 255).astype(np.uint8)
            if needs_downsample:
                final_mask = cv2.resize(work_mask, (w, h), interpolation=cv2.INTER_NEAREST)
            else:
                final_mask = work_mask
        except Exception:
            # Fallback to rectangular mask
            final_mask = np.zeros((h, w), dtype=np.uint8)
            final_mask[y1:y2, x1:x2] = 255

        return final_mask
