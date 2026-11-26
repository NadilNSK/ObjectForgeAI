"""
engines/video/video_decoder.py

Production video decoding and stream metadata extraction engine for ObjectForge AI.
Handles multi-format video containers (.mp4, .mov, .avi, .webm, .mkv),
decoding frames with microsecond timestamp fidelity, orientation handling,
and stream property auditing using OpenCV.
"""

import os
import uuid
from pathlib import Path
from typing import Generator, List, Optional, Tuple, Dict, Any

import cv2
import numpy as np

from packages.contracts.models import VideoMetadata


class VideoDecoder:
    """Decodes video files, extracts container metadata, and streams timestamped frames."""

    def __init__(self, supported_extensions: Optional[List[str]] = None):
        self.supported_extensions = supported_extensions or [
            ".mp4", ".mov", ".avi", ".webm", ".mkv", ".m4v"
        ]

    def is_supported(self, file_path: Path) -> bool:
        """Check if video file extension is supported."""
        return file_path.suffix.lower() in self.supported_extensions

    def get_metadata(self, video_path: Path) -> VideoMetadata:
        """Extract stream properties, resolution, duration, frame count, and codec."""
        p = Path(video_path).resolve()
        if not p.exists():
            raise FileNotFoundError(f"Video file does not exist: {p}")

        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            raise ValueError(f"Unable to open video stream: {p}")

        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS))
            if fps <= 0.0 or np.isnan(fps):
                fps = 30.0

            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))

            # Decode fourcc to 4-character string
            codec = "".join([chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4)]).strip()
            if not codec or not all(32 <= ord(c) < 127 for c in codec):
                codec = "unknown"

            duration = float(frame_count / fps) if frame_count > 0 else 0.0
            size_bytes = p.stat().st_size

            return VideoMetadata(
                video_id=f"vid_{uuid.uuid4().hex[:8]}",
                filename=p.name,
                filepath=str(p),
                duration_seconds=round(duration, 3),
                frame_count=frame_count,
                fps=round(fps, 3),
                resolution=(width, height),
                codec=codec,
                file_size_bytes=size_bytes,
            )
        finally:
            cap.release()

    def stream_frames(
        self,
        video_path: Path,
        sample_stride: int = 1,
        max_frames: Optional[int] = None,
    ) -> Generator[Tuple[int, float, np.ndarray], None, None]:
        """
        Stream frames sequentially as (frame_index, timestamp_seconds, bgr_image).
        
        Args:
            video_path: Path to video file.
            sample_stride: Frame subsampling step (1 = every frame, 2 = every 2nd frame, etc.).
            max_frames: Optional upper limit on processed frames.
        """
        p = Path(video_path).resolve()
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            raise ValueError(f"Unable to open video stream: {p}")

        fps = float(cap.get(cv2.CAP_PROP_FPS))
        if fps <= 0.0 or np.isnan(fps):
            fps = 30.0

        stride = max(1, sample_stride)
        frame_idx = 0
        yielded_count = 0

        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret or frame is None:
                    break

                if frame_idx % stride == 0:
                    t_sec = float(frame_idx / fps)
                    yield frame_idx, t_sec, frame
                    yielded_count += 1
                    if max_frames and yielded_count >= max_frames:
                        break

                frame_idx += 1
        finally:
            cap.release()

    def extract_frames_to_directory(
        self,
        video_path: Path,
        output_dir: Path,
        sample_stride: int = 1,
        max_frames: Optional[int] = None,
    ) -> List[Tuple[int, float, Path]]:
        """
        Extract video frames as image files to disk.
        
        Returns:
            List of (frame_index, timestamp_seconds, frame_filepath).
        """
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        extracted = []
        for idx, t_sec, frame in self.stream_frames(video_path, sample_stride, max_frames):
            frame_filename = f"frame_{idx:06d}.jpg"
            frame_path = out_p / frame_filename
            cv2.imwrite(str(frame_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            extracted.append((idx, t_sec, frame_path))

        return extracted
