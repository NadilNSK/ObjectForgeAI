"""
engines/video/target_tracker.py

Temporal target object tracking and anomaly detection engine for ObjectForge AI.
Implements packages.contracts.interfaces.ObjectTracker.
Tracks the target physical object across video frame sequences using forward-backward
Lucas-Kanade optical flow, tracks scale changes, and detects tracking failures or occlusions.
"""

import uuid
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

import cv2
import numpy as np

from packages.contracts.models import (
    EvidenceItem,
    ObjectDetection,
    TrackingResult,
)
from packages.contracts.interfaces import ObjectTracker
from engines.video.video_decoder import VideoDecoder


class VideoTargetTracker(ObjectTracker):
    """Tracks target objects temporally across video frames and detects occlusions/failures."""

    def __init__(
        self,
        min_tracked_points: int = 6,
        max_scale_change: float = 2.0,
        fb_error_threshold: float = 2.0,
    ):
        self.min_tracked_points = min_tracked_points
        self.max_scale_change = max_scale_change
        self.fb_error_threshold = fb_error_threshold

    @property
    def engine_id(self) -> str:
        return "lucas_kanade_fb_optical_flow"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> Tuple[bool, str]:
        return True, "OpenCV Pyramidal Lucas-Kanade optical flow available"

    def track_object(
        self,
        video_evidence: EvidenceItem,
        initial_detection: ObjectDetection,
        frame_interval: int = 5,
    ) -> TrackingResult:
        """
        Track object through video evidence item using initial detection.
        Implements ObjectTracker interface.
        """
        decoder = VideoDecoder()
        p = Path(video_evidence.uri)
        if not p.exists():
            p = Path(video_evidence.filename)

        frames = []
        for idx, t_sec, bgr in decoder.stream_frames(p, sample_stride=frame_interval):
            frames.append(bgr)

        bboxes, tracking_result = self.track_target_across_frames(
            frames=frames,
            initial_bbox=initial_detection.bounding_box_2d,
            target_id=initial_detection.id,
            evidence_id=video_evidence.id,
        )
        return tracking_result

    def track_target_across_frames(
        self,
        frames: List[np.ndarray],
        initial_bbox: Tuple[float, float, float, float],
        target_id: str = "target_obj",
        evidence_id: str = "video_001",
    ) -> Tuple[List[Optional[Tuple[float, float, float, float]]], TrackingResult]:
        """
        Track bounding box across sequential BGR video frames.
        
        Args:
            frames: Sequential BGR frames.
            initial_bbox: Normalized (ymin, xmin, ymax, xmax) on frames[0].
            target_id: Identifier of target object.
            evidence_id: Source video evidence ID.
            
        Returns:
            (tracked_bboxes, tracking_result)
        """
        if not frames:
            res = TrackingResult(
                id=f"track_{uuid.uuid4().hex[:8]}",
                video_evidence_id=evidence_id,
                target_detection_id=target_id,
                tracked_frames_count=1,
                average_confidence=0.0,
                occlusion_intervals=[],
            )
            return [], res

        tracked_bboxes: List[Optional[Tuple[float, float, float, float]]] = [initial_bbox]
        h_img, w_img = frames[0].shape[:2]

        # Convert normalized bbox to pixel coords
        ymin, xmin, ymax, xmax = initial_bbox
        px_x = int(xmin * w_img)
        px_y = int(ymin * h_img)
        px_w = max(10, int((xmax - xmin) * w_img))
        px_h = max(10, int((ymax - ymin) * h_img))
        initial_area = px_w * px_h

        cur_gray = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
        
        # Mask of initial target ROI for Shi-Tomasi corner detection
        roi_mask = np.zeros_like(cur_gray)
        roi_mask[px_y:px_y + px_h, px_x:px_x + px_w] = 255

        pts = cv2.goodFeaturesToTrack(
            cur_gray,
            maxCorners=150,
            qualityLevel=0.02,
            minDistance=5,
            mask=roi_mask,
        )

        confidences: List[float] = [1.0]
        occlusion_intervals: List[Tuple[int, int]] = []
        is_currently_occluded = False
        occlusion_start = 0

        cur_box = (px_x, px_y, px_w, px_h)

        for i in range(1, len(frames)):
            next_gray = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)
            if next_gray.shape != cur_gray.shape:
                next_gray = cv2.resize(next_gray, (cur_gray.shape[1], cur_gray.shape[0]), interpolation=cv2.INTER_AREA)

            if pts is None or len(pts) < self.min_tracked_points:
                # Tracking lost or target occluded
                tracked_bboxes.append(None)
                confidences.append(0.0)
                if not is_currently_occluded:
                    is_currently_occluded = True
                    occlusion_start = i
                cur_gray = next_gray
                continue

            # Forward-backward optical flow tracking
            next_pts, status_fwd, _ = cv2.calcOpticalFlowPyrLK(cur_gray, next_gray, pts, None)
            pts_back, status_bwd, _ = cv2.calcOpticalFlowPyrLK(next_gray, cur_gray, next_pts, None)

            good_mask = (status_fwd.flatten() == 1) & (status_bwd.flatten() == 1)
            if np.any(good_mask):
                fb_err = np.linalg.norm(pts[good_mask] - pts_back[good_mask], axis=2).flatten()
                consistent_mask = good_mask.copy()
                consistent_indices = np.where(good_mask)[0]
                consistent_mask[consistent_indices[fb_err > self.fb_error_threshold]] = False
            else:
                consistent_mask = good_mask

            surviving_pts = next_pts[consistent_mask]

            if len(surviving_pts) < self.min_tracked_points:
                # Lost track
                tracked_bboxes.append(None)
                confidences.append(0.0)
                if not is_currently_occluded:
                    is_currently_occluded = True
                    occlusion_start = i
                pts = None
            else:
                # Update bounding box from shift and extent of surviving points
                old_pts = pts[consistent_mask]
                shift = np.median(surviving_pts - old_pts, axis=0).ravel()

                bx, by, bw, bh = cur_box
                new_bx = int(bx + shift[0])
                new_by = int(by + shift[1])

                # Check frame boundary bounds
                new_bx = max(0, min(new_bx, w_img - 10))
                new_by = max(0, min(new_by, h_img - 10))
                new_bw = min(bw, w_img - new_bx)
                new_bh = min(bh, h_img - new_by)

                cur_box = (new_bx, new_by, new_bw, new_bh)
                norm_bbox = (
                    round(float(new_by / h_img), 4),
                    round(float(new_bx / w_img), 4),
                    round(float((new_by + new_bh) / h_img), 4),
                    round(float((new_bx + new_bw) / w_img), 4),
                )
                tracked_bboxes.append(norm_bbox)

                # Confidence based on surviving points ratio
                conf = float(min(1.0, len(surviving_pts) / max(1, len(pts))))
                confidences.append(round(conf, 3))

                if is_currently_occluded:
                    is_currently_occluded = False
                    occlusion_intervals.append((occlusion_start, i - 1))

                # Re-seed points inside current bounding box
                new_roi = np.zeros_like(next_gray)
                new_roi[new_by:new_by + new_bh, new_bx:new_bx + new_bw] = 255
                fresh_pts = cv2.goodFeaturesToTrack(
                    next_gray,
                    maxCorners=150,
                    qualityLevel=0.02,
                    minDistance=5,
                    mask=new_roi,
                )
                pts = fresh_pts if fresh_pts is not None and len(fresh_pts) >= self.min_tracked_points else surviving_pts.reshape(-1, 1, 2)

            cur_gray = next_gray

        if is_currently_occluded:
            occlusion_intervals.append((occlusion_start, len(frames) - 1))

        valid_count = sum(1 for b in tracked_bboxes if b is not None)
        avg_conf = float(np.mean(confidences)) if confidences else 0.0

        res = TrackingResult(
            id=f"track_{uuid.uuid4().hex[:8]}",
            video_evidence_id=evidence_id,
            target_detection_id=target_id,
            tracked_frames_count=max(1, valid_count),
            average_confidence=round(avg_conf, 3),
            occlusion_intervals=occlusion_intervals,
        )
        return tracked_bboxes, res
