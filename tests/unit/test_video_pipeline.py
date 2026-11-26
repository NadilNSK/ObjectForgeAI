"""
tests/unit/test_video_pipeline.py

Unit tests for ObjectForge AI Phase 01D:
Video decoding, intelligent keyframe selection, target tracking, and contracts.
"""

import sys
from pathlib import Path
import pytest
import numpy as np
import cv2

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import CaptureQualityProfile, ProcessingStatus
from packages.contracts.models import VideoMetadata, KeyframeInfo, VideoReconstructionResult
from engines.video.video_decoder import VideoDecoder
from engines.video.keyframe_selector import KeyframeSelector
from engines.video.target_tracker import VideoTargetTracker
from engines.video.video_reconstructor import VideoReconstructor


@pytest.fixture
def sample_video(tmp_path):
    """Generates a small 30-frame synthetic test video for unit testing."""
    v_path = tmp_path / "unit_test_video.mp4"
    w, h = 320, 240
    fps = 30
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(v_path), fourcc, fps, (w, h))

    for i in range(30):
        frame = np.full((h, w, 3), 120, dtype=np.uint8)
        # Moving box across frames
        x = 50 + i * 5
        cv2.rectangle(frame, (x, 80), (x + 60, 140), (255, 0, 0), -1)
        out.write(frame)
    out.release()
    return v_path


def test_video_decoder_metadata(sample_video):
    """Verify VideoDecoder extracts correct resolution, fps, and frame count."""
    decoder = VideoDecoder()
    meta = decoder.get_metadata(sample_video)
    assert meta.resolution == (320, 240)
    assert meta.frame_count == 30
    assert meta.fps == 30.0
    assert meta.duration_seconds == 1.0
    assert meta.file_size_bytes > 0


def test_video_decoder_streaming(sample_video):
    """Verify VideoDecoder streams frames with accurate sequential timestamps."""
    decoder = VideoDecoder()
    frames = list(decoder.stream_frames(sample_video, sample_stride=2))
    assert len(frames) == 15
    for idx, (f_idx, t_sec, bgr) in enumerate(frames):
        assert f_idx == idx * 2
        assert np.isclose(t_sec, (idx * 2) / 30.0, atol=1e-3)
        assert bgr.shape == (240, 320, 3)


def test_keyframe_selector_sharpness_scoring():
    """Verify modified Laplacian variance distinguishes sharp and blurred frames."""
    selector = KeyframeSelector()
    sharp = np.zeros((100, 100), dtype=np.uint8)
    sharp[20:80, 20:80] = 255
    blurred = cv2.GaussianBlur(sharp, (15, 15), 0)

    score_sharp = selector._compute_sharpness(sharp)
    score_blurred = selector._compute_sharpness(blurred)
    assert score_sharp > score_blurred
    assert score_blurred < 50.0


def test_keyframe_selector_exposure_bounds():
    """Verify exposure evaluation flags over and underexposed frames."""
    selector = KeyframeSelector(min_luminance=30.0, max_luminance=225.0)
    black = np.full((100, 100), 5, dtype=np.uint8)
    white = np.full((100, 100), 250, dtype=np.uint8)
    normal = np.full((100, 100), 128, dtype=np.uint8)

    assert selector._compute_exposure(black) < 30.0
    assert selector._compute_exposure(white) > 225.0
    assert 30.0 <= selector._compute_exposure(normal) <= 225.0


def test_keyframe_selector_selection(sample_video, tmp_path):
    """Verify KeyframeSelector extracts non-redundant keyframes from moving video."""
    selector = KeyframeSelector(profile=CaptureQualityProfile.QUICK, min_sharpness=10.0)
    out_dir = tmp_path / "keyframes"
    selected, all_recs = selector.select_keyframes_from_video(sample_video, out_dir)
    assert len(selected) >= 1
    assert all(Path(k.filepath).exists() for k in selected)


def test_target_tracker_synthetic_motion():
    """Verify VideoTargetTracker tracks a moving synthetic box with high confidence."""
    tracker = VideoTargetTracker(min_tracked_points=4)
    w, h = 320, 240
    frames = []
    for i in range(10):
        f = np.full((h, w, 3), 100, dtype=np.uint8)
        # High contrast pattern inside box for corner tracking
        x = 50 + i * 4
        y = 60
        f[y:y+40, x:x+40] = 220
        f[y+10:y+30, x+10:x+30] = 30
        frames.append(f)

    initial_bbox = (float(60 / h), float(50 / w), float(100 / h), float(90 / w))
    bboxes, result = tracker.track_target_across_frames(
        frames=frames,
        initial_bbox=initial_bbox,
        target_id="test_box",
    )
    assert len(bboxes) == 10
    assert result.tracked_frames_count >= 8
    assert result.average_confidence > 0.4


def test_target_tracker_occlusion_handling():
    """Verify VideoTargetTracker detects occlusion when object disappears."""
    tracker = VideoTargetTracker(min_tracked_points=4)
    w, h = 320, 240
    frames = []
    # Frame 0: visible
    f0 = np.full((h, w, 3), 50, dtype=np.uint8)
    f0[60:100, 50:90] = 220
    frames.append(f0)
    # Frame 1: sudden complete black occlusion
    frames.append(np.full((h, w, 3), 0, dtype=np.uint8))

    bboxes, result = tracker.track_target_across_frames(
        frames=frames,
        initial_bbox=(60/h, 50/w, 100/h, 90/w),
    )
    assert len(bboxes) == 2
    assert bboxes[1] is None  # Second frame marked occluded/lost
    assert len(result.occlusion_intervals) >= 1


def test_video_reconstructor_unsupported_input(tmp_path):
    """Verify VideoReconstructor handles missing or invalid evidence gracefully."""
    reconstructor = VideoReconstructor()
    out = tmp_path / "empty_run"
    res = reconstructor.reconstruct_from_video(
        input_source=tmp_path / "nonexistent.mp4",
        output_dir=out,
    )
    assert res.status == ProcessingStatus.FAILED
    assert len(res.error_messages) > 0
    assert len(res.actionable_guidance) > 0
    assert (out / "video_reconstruction_summary.json").exists()
