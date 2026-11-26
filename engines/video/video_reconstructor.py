"""
engines/video/video_reconstructor.py

End-to-end Video-to-3D Reconstruction Pipeline Coordinator for ObjectForge AI.
Integrates:
1. Video decoding & metadata extraction (VideoDecoder)
2. Intelligent keyframe selection with motion blur & redundancy filters (KeyframeSelector)
3. Target object detection & temporal optical flow tracking (VideoTargetTracker)
4. Mixed photo & multi-video evidence unification
5. Structure-from-Motion camera registration & dense photogrammetry (TexturedReconstructor)
6. Automated UV parameterization, PBR material generation, and headless Blender validation
"""

import os
import sys
import json
import time
import uuid
import shutil
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any, Union

import cv2
import numpy as np

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import (
    CaptureQualityProfile,
    ProcessingStatus,
)
from packages.contracts.models import (
    VideoMetadata,
    KeyframeInfo,
    TrackingResult,
    TexturedReconstructionResult,
    VideoReconstructionResult,
)
from engines.video.video_decoder import VideoDecoder
from engines.video.keyframe_selector import KeyframeSelector
from engines.video.target_tracker import VideoTargetTracker
from engines.texture.textured_reconstructor import TexturedReconstructor
from engines.vision.detector import UnifiedObjectDetector


class VideoReconstructor:
    """Master pipeline coordinator transforming raw video streams into textured 3D digital assets."""

    def __init__(
        self,
        profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        sfm_engine: str = "pycolmap",
        device: str = "cpu",
        texture_resolution: Tuple[int, int] = (1024, 1024),
        unwrap_method: str = "auto",
        min_sharpness: float = 20.0,
        max_keyframes: Optional[int] = None,
    ):
        self.profile = profile
        self.sfm_engine = sfm_engine
        self.device = device
        self.texture_resolution = texture_resolution
        self.unwrap_method = unwrap_method
        self.min_sharpness = min_sharpness
        self.max_keyframes = max_keyframes

        self.decoder = VideoDecoder()
        self.selector = KeyframeSelector(
            profile=profile,
            min_sharpness=min_sharpness,
            max_keyframes=max_keyframes,
        )
        self.tracker = VideoTargetTracker()
        self.textured_reconstructor = TexturedReconstructor(
            sfm_engine=sfm_engine,
            device=device,
            texture_resolution=texture_resolution,
            unwrap_method=unwrap_method,
        )

    def reconstruct_from_video(
        self,
        input_source: Union[str, Path, List[Union[str, Path]]],
        output_dir: Union[str, Path],
        target_prompt: Optional[str] = None,
        mesh_path: Optional[Union[str, Path]] = None,
        verify_with_blender: bool = True,
    ) -> VideoReconstructionResult:
        """
        Execute end-to-end video-to-3D reconstruction.
        
        Args:
            input_source: Video file path, directory of videos/photos, or list of file paths.
            output_dir: Directory where keyframes, 3D meshes, textures, and logs are saved.
            target_prompt: Optional object label to focus detection and tracking.
            mesh_path: Optional pre-existing polygonal mesh geometry.
            verify_with_blender: Whether to launch headless Blender to package .blend and render preview.
            
        Returns:
            VideoReconstructionResult domain contract.
        """
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        job_id = f"vrec_{uuid.uuid4().hex[:8]}"

        def get_mem_mb() -> float:
            if psutil is not None:
                try:
                    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
                except Exception:
                    pass
            return 0.0

        t0 = time.perf_counter()
        error_messages: List[str] = []
        actionable_guidance: List[str] = []

        # 1. Step 1: Discover & Classify Evidence Sources (Videos and Still Photos)
        print(f"\n[Video Pipeline] Step 1: Ingesting evidence sources...")
        video_paths: List[Path] = []
        still_photo_paths: List[Path] = []

        if isinstance(input_source, (list, tuple)):
            for item in input_source:
                p = Path(item).resolve()
                if p.is_file():
                    if self.decoder.is_supported(p):
                        video_paths.append(p)
                    elif p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"]:
                        still_photo_paths.append(p)
        else:
            in_p = Path(input_source).resolve()
            if in_p.is_file():
                if self.decoder.is_supported(in_p):
                    video_paths.append(in_p)
                elif in_p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                    still_photo_paths.append(in_p)
            elif in_p.is_dir():
                for p in sorted(in_p.iterdir()):
                    if p.is_file():
                        if self.decoder.is_supported(p):
                            video_paths.append(p)
                        elif p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                            still_photo_paths.append(p)

        if not video_paths and not still_photo_paths:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = f"No supported video or photographic evidence found in input: {input_source}"
            error_messages.append(err)
            actionable_guidance.append("Provide at least one valid video file (.mp4, .mov, .avi) or high-resolution photograph.")
            failed_res = VideoReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                source_videos=[],
                total_extracted_frames=0,
                selected_keyframes_count=0,
                keyframes=[],
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
                actionable_guidance=actionable_guidance,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 2. Step 2: Decode Metadata & Select Intelligent Keyframes
        print(f"\n[Video Pipeline] Step 2: Decoding video streams and extracting keyframes...")
        video_metas: List[VideoMetadata] = []
        total_raw_frames = 0
        all_keyframes: List[KeyframeInfo] = []
        keyframes_dir = out_p / "keyframes"
        keyframes_dir.mkdir(parents=True, exist_ok=True)

        for v_idx, v_path in enumerate(video_paths):
            try:
                meta = self.decoder.get_metadata(v_path)
                video_metas.append(meta)
                total_raw_frames += meta.frame_count
                print(f"  -> Video [{v_path.name}]: {meta.resolution[0]}x{meta.resolution[1]}, {meta.fps} fps, {meta.duration_seconds}s, {meta.frame_count} frames")

                v_kf_dir = keyframes_dir / f"video_{v_idx:02d}"
                selected_kfs, evaluated = self.selector.select_keyframes_from_video(
                    video_path=v_path,
                    output_dir=v_kf_dir,
                    video_metadata=meta,
                )
                all_keyframes.extend(selected_kfs)
                print(f"     Selected {len(selected_kfs)} keyframes from {meta.frame_count} raw frames.")
            except Exception as e:
                err = f"Error processing video stream {v_path.name}: {str(e)}"
                error_messages.append(err)

        # Ingest any complementary still photos (Mixed Modality)
        if still_photo_paths:
            print(f"  -> Incorporating {len(still_photo_paths)} supplemental still photographs...")
            photos_dir = keyframes_dir / "supplemental_photos"
            photos_dir.mkdir(parents=True, exist_ok=True)
            for p_idx, p_path in enumerate(still_photo_paths):
                dest_p = photos_dir / f"photo_{p_idx:03d}_{p_path.name}"
                shutil.copy2(str(p_path), str(dest_p))
                kf_rec = KeyframeInfo(
                    keyframe_id=f"photo_{uuid.uuid4().hex[:8]}",
                    video_id="supplemental_still_photos",
                    frame_index=p_idx,
                    timestamp_seconds=0.0,
                    sharpness_score=100.0,
                    exposure_score=128.0,
                    parallax_score=20.0,
                    filepath=str(dest_p),
                    is_selected=True,
                )
                all_keyframes.append(kf_rec)

        # Assemble unified flat collection of keyframe image paths
        unified_images_dir = out_p / "unified_images"
        unified_images_dir.mkdir(parents=True, exist_ok=True)
        unified_image_paths: List[Path] = []

        for k_idx, kf in enumerate(all_keyframes):
            if kf.is_selected and Path(kf.filepath).exists():
                src_f = Path(kf.filepath)
                dst_f = unified_images_dir / f"view_{k_idx:03d}_{src_f.name}"
                if not dst_f.exists():
                    shutil.copy2(str(src_f), str(dst_f))
                unified_image_paths.append(dst_f)

        selected_count = len(unified_image_paths)
        print(f"[Video Pipeline] Total unified reconstruction views assembled: {selected_count}")

        # Check for insufficient keyframe evidence (e.g. stationary or severe blur)
        if selected_count < 2:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = f"Insufficient keyframes ({selected_count}) extracted for 3D reconstruction."
            error_messages.append(err)
            actionable_guidance.append("Ensure the camera moves along an orbital arc with active baseline parallax around the object.")
            actionable_guidance.append("Avoid fast erratic camera movements that induce heavy motion blur.")
            failed_res = VideoReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                source_videos=video_metas,
                total_extracted_frames=total_raw_frames,
                selected_keyframes_count=selected_count,
                keyframes=all_keyframes,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
                actionable_guidance=actionable_guidance,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 3. Step 3: Target Object Tracking & Anomaly Diagnosis (Optional)
        tracking_result = None
        mask_dir = None

        if target_prompt:
            print(f"\n[Video Pipeline] Step 3: Tracking target object '{target_prompt}'...")
            try:
                # Load first keyframe to detect target object
                first_kf_path = unified_image_paths[0]
                detector = UnifiedObjectDetector(device=self.device)
                detections = detector.detect_from_path(
                    first_kf_path,
                    confidence_threshold=0.25,
                    text_prompt=target_prompt,
                    evidence_id="view_000",
                )
                matching_dets = [d for d in detections if target_prompt.lower() in d.label.lower()]
                target_det = matching_dets[0] if matching_dets else (detections[0] if detections else None)

                if target_det:
                    frames_bgr = [cv2.imread(str(p)) for p in unified_image_paths]
                    tracked_bboxes, tracking_result = self.tracker.track_target_across_frames(
                        frames=frames_bgr,
                        initial_bbox=target_det.bounding_box_2d,
                        target_id=target_det.id,
                        evidence_id="video_recon",
                    )
                    print(f"  -> Object tracked across {tracking_result.tracked_frames_count} frames with confidence {tracking_result.average_confidence:.2f}")

                    if tracking_result.occlusion_intervals:
                        print(f"  [Warning] Detected {len(tracking_result.occlusion_intervals)} occlusion intervals during recording.")
                        actionable_guidance.append("Ensure the physical object remains unoccluded by hands or obstacles throughout recording.")
            except Exception as e:
                print(f"  [Notice] Tracking skipped or encountered minor issue: {e}")

        # 4. Step 4: Dispatch to Photogrammetry & Texturing Engine
        print(f"\n[Video Pipeline] Step 4: Executing photogrammetric reconstruction from selected keyframes...")
        textured_res = self.textured_reconstructor.reconstruct_textured_from_directory(
            image_dir=unified_images_dir,
            output_dir=out_p / "photogrammetry",
            mesh_path=mesh_path,
            mask_dir=mask_dir,
            verify_with_blender=verify_with_blender,
        )

        duration = time.perf_counter() - t0
        peak_mem = get_mem_mb()

        # Handle photogrammetry completion / failure
        status = textured_res.status
        mesh_glb = textured_res.mesh_glb_path
        mesh_obj = textured_res.mesh_obj_path
        blend_file = textured_res.blend_path

        if status != ProcessingStatus.COMPLETED or not mesh_glb or not Path(mesh_glb).exists():
            status = ProcessingStatus.FAILED
            err = "Photogrammetric reconstruction failed to produce a valid 3D asset from keyframes."
            error_messages.append(err)
            if textured_res.error_messages:
                error_messages.extend(textured_res.error_messages)
            actionable_guidance.append("Increase camera overlap and ensure consistent lighting during video capture.")

        final_res = VideoReconstructionResult(
            id=job_id,
            status=status,
            source_videos=video_metas,
            total_extracted_frames=total_raw_frames,
            selected_keyframes_count=selected_count,
            keyframes=all_keyframes,
            tracking_result=tracking_result,
            textured_reconstruction=textured_res,
            mesh_glb_path=str(mesh_glb) if mesh_glb else None,
            mesh_obj_path=str(mesh_obj) if mesh_obj else None,
            blend_path=str(blend_file) if blend_file else None,
            execution_duration_seconds=round(duration, 2),
            memory_peak_mb=peak_mem,
            error_messages=error_messages,
            actionable_guidance=actionable_guidance,
        )

        self._save_summary_manifest(final_res, out_p)
        return final_res

    def _save_summary_manifest(self, result: VideoReconstructionResult, out_dir: Path) -> Path:
        """Write structured summary manifest adhering to domain contracts."""
        manifest_p = out_dir / "video_reconstruction_summary.json"
        with open(manifest_p, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))
        return manifest_p
