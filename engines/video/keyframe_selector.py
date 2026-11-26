"""
engines/video/keyframe_selector.py

Intelligent multi-criteria video keyframe extraction engine for ObjectForge AI.
Filters frames based on:
1. Sharpness / motion blur (modified Laplacian variance)
2. Exposure quality & dynamic range
3. Temporal baseline parallax & camera motion
4. Feature covisibility & redundancy avoidance
"""

import os
import uuid
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

import cv2
import numpy as np

from packages.contracts.enums import CaptureQualityProfile
from packages.contracts.models import KeyframeInfo, VideoMetadata
from engines.video.video_decoder import VideoDecoder


class KeyframeSelector:
    """Intelligently filters and selects optimal reconstruction keyframes from video streams."""

    def __init__(
        self,
        profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        min_sharpness: float = 20.0,
        min_luminance: float = 25.0,
        max_luminance: float = 230.0,
        min_parallax_px: float = 15.0,
        min_covisibility_matches: int = 30,
        max_keyframes: Optional[int] = None,
    ):
        self.profile = profile
        self.min_sharpness = min_sharpness
        self.min_luminance = min_luminance
        self.max_luminance = max_luminance
        self.min_parallax_px = min_parallax_px
        self.min_covisibility_matches = min_covisibility_matches
        self.max_keyframes = max_keyframes or self._get_profile_max(profile)

        # Feature detector for inter-frame parallax and covisibility
        self.orb = cv2.ORB_create(nfeatures=500, fastThreshold=15)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    def _get_profile_max(self, profile: CaptureQualityProfile) -> int:
        if profile == CaptureQualityProfile.QUICK:
            return 16
        elif profile == CaptureQualityProfile.PROFESSIONAL:
            return 60
        return 30  # STANDARD

    def _compute_sharpness(self, gray: np.ndarray) -> float:
        """Calculate modified Laplacian variance as a measure of high-frequency sharpness."""
        lap = cv2.Laplacian(gray, cv2.CV_64F)
        return float(np.var(lap))

    def _compute_exposure(self, gray: np.ndarray) -> float:
        """Calculate mean frame luminance [0.0, 255.0]."""
        return float(np.mean(gray))

    def _compute_dhash(self, gray: np.ndarray) -> int:
        """Calculate 64-bit difference hash for perceptual redundancy checking."""
        resized = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
        diff = resized[:, 1:] > resized[:, :-1]
        val = 0
        for bit in diff.flatten():
            val = (val << 1) | int(bit)
        return val

    def _hamming_distance(self, h1: int, h2: int) -> int:
        """Calculate bitwise Hamming distance between two 64-bit hashes."""
        return bin(h1 ^ h2).count("1")

    def _evaluate_motion_parallax(
        self,
        gray_prev: np.ndarray,
        gray_curr: np.ndarray,
    ) -> Tuple[float, int]:
        """
        Estimate mean feature displacement and match count between two frames.
        Returns:
            (mean_displacement_pixels, match_count)
        """
        kp1, des1 = self.orb.detectAndCompute(gray_prev, None)
        kp2, des2 = self.orb.detectAndCompute(gray_curr, None)

        if des1 is None or des2 is None or len(kp1) < 10 or len(kp2) < 10:
            # Fallback to sparse optical flow if ORB features are sparse
            pts1 = cv2.goodFeaturesToTrack(gray_prev, maxCorners=100, qualityLevel=0.01, minDistance=10)
            if pts1 is None or len(pts1) < 8:
                return 0.0, 0
            pts2, status, _ = cv2.calcOpticalFlowPyrLK(gray_prev, gray_curr, pts1, None)
            good1 = pts1[status.flatten() == 1]
            good2 = pts2[status.flatten() == 1]
            if len(good1) < 6:
                return 0.0, len(good1)
            displacements = np.linalg.norm(good2 - good1, axis=1)
            return float(np.mean(displacements)), len(good1)

        matches = self.matcher.match(des1, des2)
        if len(matches) < 8:
            return 0.0, len(matches)

        # Calculate displacements between matched keypoint coordinates
        disp = [
            np.linalg.norm(np.array(kp1[m.queryIdx].pt) - np.array(kp2[m.trainIdx].pt))
            for m in matches
        ]
        return float(np.mean(disp)), len(matches)

    def select_keyframes_from_video(
        self,
        video_path: Path,
        output_dir: Path,
        video_metadata: Optional[VideoMetadata] = None,
    ) -> Tuple[List[KeyframeInfo], List[KeyframeInfo]]:
        """
        Process video and extract optimal keyframes to output_dir.
        
        Returns:
            (selected_keyframes, all_evaluated_records)
        """
        decoder = VideoDecoder()
        meta = video_metadata or decoder.get_metadata(video_path)
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        # Determine subsampling stride based on total frames and target max keyframes
        total_frames = max(1, meta.frame_count)
        ideal_target = self.max_keyframes
        stride = max(1, total_frames // (ideal_target * 3))

        selected: List[KeyframeInfo] = []
        all_evaluated: List[KeyframeInfo] = []

        last_accepted_gray: Optional[np.ndarray] = None
        last_accepted_hash: Optional[int] = None

        for frame_idx, t_sec, bgr_frame in decoder.stream_frames(video_path, sample_stride=stride):
            gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
            sharpness = self._compute_sharpness(gray)
            luminance = self._compute_exposure(gray)
            cur_hash = self._compute_dhash(gray)

            # Test 1: Sharpness / Motion Blur
            if sharpness < self.min_sharpness:
                rec = KeyframeInfo(
                    keyframe_id=f"kf_{uuid.uuid4().hex[:8]}",
                    video_id=meta.video_id,
                    frame_index=frame_idx,
                    timestamp_seconds=t_sec,
                    sharpness_score=round(sharpness, 2),
                    exposure_score=round(luminance, 2),
                    parallax_score=0.0,
                    filepath="",
                    is_selected=False,
                    rejection_reason="motion_blur",
                )
                all_evaluated.append(rec)
                continue

            # Test 2: Exposure Bounds
            if luminance < self.min_luminance or luminance > self.max_luminance:
                rec = KeyframeInfo(
                    keyframe_id=f"kf_{uuid.uuid4().hex[:8]}",
                    video_id=meta.video_id,
                    frame_index=frame_idx,
                    timestamp_seconds=t_sec,
                    sharpness_score=round(sharpness, 2),
                    exposure_score=round(luminance, 2),
                    parallax_score=0.0,
                    filepath="",
                    is_selected=False,
                    rejection_reason="poor_exposure",
                )
                all_evaluated.append(rec)
                continue

            # Test 3: Baseline Parallax & Redundancy Check
            parallax_disp = 0.0
            if last_accepted_gray is not None:
                # Perceptual hash distance check
                h_dist = self._hamming_distance(last_accepted_hash, cur_hash)
                parallax_disp, matches_count = self._evaluate_motion_parallax(last_accepted_gray, gray)

                if h_dist <= 3 and parallax_disp < self.min_parallax_px:
                    rec = KeyframeInfo(
                        keyframe_id=f"kf_{uuid.uuid4().hex[:8]}",
                        video_id=meta.video_id,
                        frame_index=frame_idx,
                        timestamp_seconds=t_sec,
                        sharpness_score=round(sharpness, 2),
                        exposure_score=round(luminance, 2),
                        parallax_score=round(parallax_disp, 2),
                        filepath="",
                        is_selected=False,
                        rejection_reason="redundant_stationary",
                    )
                    all_evaluated.append(rec)
                    continue

            # Frame passed all filters: accept as keyframe!
            kf_filename = f"keyframe_{len(selected):03d}_f{frame_idx:06d}.jpg"
            kf_path = out_p / kf_filename
            cv2.imwrite(str(kf_path), bgr_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])

            rec = KeyframeInfo(
                keyframe_id=f"kf_{uuid.uuid4().hex[:8]}",
                video_id=meta.video_id,
                frame_index=frame_idx,
                timestamp_seconds=t_sec,
                sharpness_score=round(sharpness, 2),
                exposure_score=round(luminance, 2),
                parallax_score=round(parallax_disp, 2),
                filepath=str(kf_path),
                is_selected=True,
            )
            selected.append(rec)
            all_evaluated.append(rec)

            last_accepted_gray = gray
            last_accepted_hash = cur_hash

            if len(selected) >= self.max_keyframes:
                break

        return selected, all_evaluated
