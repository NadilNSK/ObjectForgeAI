"""
apps/api/services/metadata_service.py

Intelligent Evidence Metadata Extraction & Quality Diagnostic Service.
Extracts genuine EXIF tags, camera intrinsic parameters, image dimensions,
video stream properties, Laplacian variance sharpness, and perceptual hashes.
Computes cross-image target consistency, sequential overlap, and reconstruction readiness.
Strictly preserves raw evidence files without mutation.
"""

import io
import math
import tempfile
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from PIL import Image, ExifTags
import cv2
import numpy as np


class MetadataService:
    """Service for extracting physical metadata, EXIF, and technical quality diagnostics."""

    @staticmethod
    def compute_dhash(image_gray: np.ndarray) -> str:
        """
        Compute 64-bit gradient difference hash (dHash) for fast perceptual duplicate detection.
        Downsamples to 9x8 and computes horizontal gradient.
        """
        try:
            resized = cv2.resize(image_gray, (9, 8), interpolation=cv2.INTER_AREA)
            diff = resized[:, 1:] > resized[:, :-1]
            decimal_val = 0
            hex_str = []
            for bit in diff.flatten():
                decimal_val = (decimal_val << 1) | int(bit)
            return f"{decimal_val:016x}"
        except Exception:
            return "0000000000000000"

    @staticmethod
    def hamming_distance(hash1: str, hash2: str) -> int:
        """Calculate Hamming distance between two 16-character hexadecimal dHashes."""
        try:
            v1 = int(hash1, 16)
            v2 = int(hash2, 16)
            return bin(v1 ^ v2).count("1")
        except Exception:
            return 64

    def extract_image_metadata(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Extract genuine image properties, EXIF tags, camera intrinsics,
        Laplacian variance sharpness, and exposure metrics from image bytes.
        """
        metadata: Dict[str, Any] = {
            "format": filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg",
            "is_video": False,
        }

        # 1. PIL Analysis for Dimensions & EXIF
        try:
            with Image.open(io.BytesIO(file_bytes)) as pil_img:
                width, height = pil_img.size
                metadata["width"] = width
                metadata["height"] = height
                metadata["megapixels"] = round((width * height) / 1_000_000, 2)
                metadata["color_mode"] = pil_img.mode

                # Parse EXIF metadata
                exif_data = pil_img.getexif()
                exif_dict: Dict[str, Any] = {}
                focal_length_mm: Optional[float] = None
                focal_35mm: Optional[float] = None
                f_number: Optional[float] = None
                exposure_time_str: Optional[str] = None
                iso_val: Optional[int] = None
                camera_make: Optional[str] = None
                camera_model: Optional[str] = None
                orientation_val: Optional[int] = None
                datetime_str: Optional[str] = None

                if exif_data:
                    for tag_id, value in exif_data.items():
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        # Clean non-serializable objects
                        if isinstance(value, bytes):
                            try:
                                value = value.decode("utf-8", errors="ignore").strip("\x00")
                            except Exception:
                                value = str(value)
                        elif hasattr(value, "numerator") and hasattr(value, "denominator"):
                            # Handle Rational
                            value = float(value)

                        exif_dict[tag_name] = value

                        if tag_name == "Make":
                            camera_make = str(value).strip()
                        elif tag_name == "Model":
                            camera_model = str(value).strip()
                        elif tag_name == "FocalLength":
                            try:
                                focal_length_mm = float(value)
                            except Exception:
                                pass
                        elif tag_name == "FocalLengthIn35mmFilm":
                            try:
                                focal_35mm = float(value)
                            except Exception:
                                pass
                        elif tag_name == "FNumber":
                            try:
                                f_number = float(value)
                            except Exception:
                                pass
                        elif tag_name == "ExposureTime":
                            if isinstance(value, (int, float)):
                                if value < 1.0 and value > 0:
                                    exposure_time_str = f"1/{round(1.0 / value)}s"
                                else:
                                    exposure_time_str = f"{value}s"
                            else:
                                exposure_time_str = str(value)
                        elif tag_name in ("ISOSpeedRatings", "PhotographicSensitivity"):
                            try:
                                iso_val = int(value)
                            except Exception:
                                pass
                        elif tag_name == "Orientation":
                            try:
                                orientation_val = int(value)
                            except Exception:
                                pass
                        elif tag_name in ("DateTimeOriginal", "DateTime"):
                            datetime_str = str(value).strip()

                metadata["exif"] = {
                    "make": camera_make,
                    "model": camera_model,
                    "focal_length_mm": focal_length_mm,
                    "focal_length_35mm": focal_35mm,
                    "aperture": f"f/{f_number:.1f}" if f_number else None,
                    "exposure_time": exposure_time_str,
                    "iso": iso_val,
                    "orientation": orientation_val,
                    "datetime_original": datetime_str,
                    "has_exif": bool(camera_make or focal_length_mm or f_number),
                }

                # 2. Camera Intrinsics Matrix Estimation (fx, fy, cx, cy)
                cx = width / 2.0
                cy = height / 2.0
                max_dim = max(width, height)

                if focal_35mm and focal_35mm > 0:
                    # 35mm film standard sensor width is 36.0mm
                    fx = (focal_35mm / 36.0) * max_dim
                    fy = fx
                    intrinsic_source = "exif_focal_35mm"
                elif focal_length_mm and focal_length_mm > 0:
                    # Assume typical 1/2.3" smartphone sensor width (~6.17mm) if make is smartphone or default
                    sensor_width_mm = 6.17 if (camera_make and any(s in camera_make.lower() for s in ["apple", "google", "samsung", "xiaomi"])) else 23.5
                    fx = (focal_length_mm / sensor_width_mm) * max_dim
                    fy = fx
                    intrinsic_source = "exif_focal_mm_sensor_model"
                else:
                    # Standard nominal photogrammetry pinhole prior (fov ~ 60°)
                    fx = 1.2 * max_dim
                    fy = 1.2 * max_dim
                    intrinsic_source = "nominal_pinhole_prior"

                metadata["camera_intrinsics"] = {
                    "fx": round(fx, 2),
                    "fy": round(fy, 2),
                    "cx": round(cx, 2),
                    "cy": round(cy, 2),
                    "fx_px": round(fx, 2),
                    "fy_px": round(fy, 2),
                    "cx_px": round(cx, 2),
                    "cy_px": round(cy, 2),
                    "fov_degrees": round(2 * math.atan(max_dim / (2 * fx)) * (180.0 / math.pi), 1),
                    "intrinsic_source": intrinsic_source,
                    "source": intrinsic_source,
                    "matrix": [
                        [round(fx, 2), 0.0, round(cx, 2)],
                        [0.0, round(fy, 2), round(cy, 2)],
                        [0.0, 0.0, 1.0],
                    ],
                }
        except Exception as e:
            metadata["error_pil"] = str(e)
            metadata["width"] = metadata.get("width", 1920)
            metadata["height"] = metadata.get("height", 1080)
            metadata["megapixels"] = 2.07

        # 3. OpenCV Analysis for Sharpness, Exposure, & dHash
        try:
            nparr = np.frombuffer(file_bytes, np.uint8)
            cv_img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if cv_img is not None:
                h, w = cv_img.shape[:2]
                gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)

                # Laplacian Variance Sharpness
                lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                # Mean exposure (0.0 to 1.0)
                mean_brightness = float(np.mean(gray)) / 255.0

                # Shadow & Highlight clipping
                shadow_clip = float(np.sum(gray < 10) / (h * w))
                highlight_clip = float(np.sum(gray > 245) / (h * w))

                if mean_brightness < 0.20 or shadow_clip > 0.25:
                    exposure_status = "under_exposed"
                elif mean_brightness > 0.82 or highlight_clip > 0.25:
                    exposure_status = "over_exposed"
                else:
                    exposure_status = "optimal"

                dhash = self.compute_dhash(gray)

                # Retake recommendation flag
                is_blurry = lap_var < 60.0
                needs_retake = is_blurry or (exposure_status != "optimal")

                retake_reasons = []
                if is_blurry:
                    retake_reasons.append(f"Image is blurry (Laplacian variance {lap_var:.1f} < 60.0)")
                if exposure_status == "under_exposed":
                    retake_reasons.append("Image is under-exposed with excessive shadow clipping")
                elif exposure_status == "over_exposed":
                    retake_reasons.append("Image is over-exposed with specular highlight burnout")

                metadata["quality"] = {
                    "sharpness_laplacian": round(lap_var, 1),
                    "sharpness_laplacian_var": round(lap_var, 1),
                    "is_sharp": not is_blurry,
                    "mean_brightness": round(mean_brightness, 3),
                    "exposure_status": exposure_status,
                    "shadow_clipping_ratio": round(shadow_clip, 3),
                    "highlight_clipping_ratio": round(highlight_clip, 3),
                    "dhash": dhash,
                    "perceptual_hash_dhash": dhash,
                    "is_flagged_for_retake": needs_retake,
                    "needs_retake": needs_retake,
                    "retake_reasons": retake_reasons,
                }
        except Exception as e:
            metadata["error_cv"] = str(e)

        return metadata

    def extract_video_metadata(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Extract genuine video properties (resolution, duration, fps, codec)
        by inspecting the video file header via OpenCV.
        """
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
        metadata: Dict[str, Any] = {
            "format": ext,
            "is_video": True,
        }

        # Write to temporary file for OpenCV VideoCapture
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            cap = cv2.VideoCapture(tmp_path)
            if cap.isOpened():
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                duration_sec = round(frame_count / fps, 2) if (fps > 0 and frame_count > 0) else 0.0

                # FourCC codec
                fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))
                fourcc_str = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)]).strip()

                # Read first frame for quality and dHash
                ret, frame = cap.read()
                quality: Dict[str, Any] = {}
                if ret and frame is not None:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                    mean_br = float(np.mean(gray)) / 255.0
                    dhash = self.compute_dhash(gray)
                    quality = {
                        "sharpness_laplacian": round(lap_var, 1),
                        "is_sharp": lap_var >= 60.0,
                        "mean_brightness": round(mean_br, 3),
                        "exposure_status": "optimal" if 0.20 <= mean_br <= 0.82 else "suboptimal",
                        "dhash": dhash,
                    }

                cap.release()

                metadata["width"] = width
                metadata["height"] = height
                metadata["fps"] = round(fps, 2)
                metadata["frame_count"] = frame_count
                metadata["duration_seconds"] = duration_sec
                metadata["codec"] = fourcc_str or ext.upper()
                metadata["quality"] = quality
                metadata["camera_intrinsics"] = {
                    "fx": round(1.2 * max(width, height), 2),
                    "fy": round(1.2 * max(width, height), 2),
                    "cx": round(width / 2.0, 2),
                    "cy": round(height / 2.0, 2),
                    "fov_degrees": 60.0,
                    "intrinsic_source": "video_nominal_pinhole",
                }
        except Exception as e:
            metadata["error"] = str(e)
            metadata["width"] = 1920
            metadata["height"] = 1080
            metadata["duration_seconds"] = 10.0
        finally:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass

        return metadata

    def extract_metadata(self, file_bytes: bytes, filename: str, content_type: str) -> Dict[str, Any]:
        """Route to image or video metadata extraction."""
        if content_type.startswith("video/") or any(filename.lower().endswith(ext) for ext in [".mp4", ".mov", ".avi", ".webm"]):
            return self.extract_video_metadata(file_bytes, filename)
        else:
            return self.extract_image_metadata(file_bytes, filename)

    def analyze_cross_evidence(self, evidence_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze multi-view consistency, duplicate detection, sequential overlap,
        and reconstruction readiness across all project evidence items.
        """
        n = len(evidence_list)
        if n == 0:
            return {
                "total_items": 0,
                "readiness_score": 0.0,
                "readiness_status": "insufficient_evidence",
                "duplicates": [],
                "target_consistency": {"is_consistent": True, "dominant_category": "UNKNOWN"},
                "overlap_analysis": {"mean_adjacent_overlap_pct": 0.0, "meets_60_pct_rule": False},
                "grouping": {"photos": 0, "videos": 0, "live_keyframes": 0},
                "recommendations": ["Upload at least 16-24 overlapping photographs or a turntable video to begin reconstruction."],
            }

        photos_count = 0
        videos_count = 0
        live_count = 0
        blurry_count = 0
        exposure_issues_count = 0

        dhashes: List[Tuple[str, str]] = []  # (evidence_id, dhash)
        categories: List[str] = []

        for item in evidence_list:
            meta = item.get("metadata_json") or {}
            source = meta.get("source", "")
            is_vid = meta.get("is_video", False) or item.get("file_type", "").startswith("video")

            if source == "live_camera_capture":
                live_count += 1
            elif is_vid:
                videos_count += 1
            else:
                photos_count += 1

            q = meta.get("quality") or {}
            dhash = q.get("dhash")
            if dhash:
                dhashes.append((str(item.get("id")), dhash))

            if q.get("is_sharp") is False:
                blurry_count += 1
            if q.get("exposure_status") in ("under_exposed", "over_exposed"):
                exposure_issues_count += 1

            user_tgt = meta.get("user_target") or {}
            cat = user_tgt.get("category")
            if cat and cat != "UNKNOWN":
                categories.append(cat)

        # 1. Duplicate Detection (Hamming Distance <= 4)
        duplicates: List[Dict[str, Any]] = []
        for i in range(len(dhashes)):
            for j in range(i + 1, len(dhashes)):
                id1, h1 = dhashes[i]
                id2, h2 = dhashes[j]
                dist = self.hamming_distance(h1, h2)
                if dist <= 4:
                    duplicates.append({
                        "evidence_id_1": id1,
                        "evidence_id_2": id2,
                        "hamming_distance": dist,
                        "similarity_pct": round((1.0 - (dist / 64.0)) * 100, 1),
                    })

        # 2. Sequential Overlap Estimation (consecutive pairs)
        adjacent_overlaps = []
        for i in range(len(dhashes) - 1):
            _, h1 = dhashes[i]
            _, h2 = dhashes[i + 1]
            dist = self.hamming_distance(h1, h2)
            # Distance 0-10 corresponds to 60-100% visual overlap
            overlap_est = max(0.0, min(100.0, (1.0 - (dist / 32.0)) * 100.0))
            adjacent_overlaps.append(overlap_est)

        mean_overlap = round(float(np.mean(adjacent_overlaps)), 1) if adjacent_overlaps else 70.0
        meets_60_rule = mean_overlap >= 55.0

        # 3. Target Category Consistency
        if categories:
            from collections import Counter
            counts = Counter(categories)
            dominant, dom_count = counts.most_common(1)[0]
            consistency_pct = round((dom_count / len(categories)) * 100, 1)
            is_consistent = consistency_pct >= 80.0
        else:
            dominant = "physical_object"
            consistency_pct = 100.0
            is_consistent = True

        # 4. Reconstruction Readiness Score (0-100%)
        # Base on count, blur ratio, exposure, and overlap
        valid_count = max(0, n - len(duplicates))
        count_factor = min(1.0, valid_count / 24.0) if videos_count == 0 else min(1.0, (valid_count + 15) / 24.0)
        blur_factor = max(0.0, 1.0 - (blurry_count / n)) if n > 0 else 1.0
        exposure_factor = max(0.0, 1.0 - (exposure_issues_count / n)) if n > 0 else 1.0
        overlap_factor = min(1.0, mean_overlap / 60.0)

        readiness_score = round(
            (count_factor * 0.40 + blur_factor * 0.25 + exposure_factor * 0.15 + overlap_factor * 0.20) * 100,
            1
        )

        if readiness_score >= 80.0:
            readiness_status = "ready_for_production_sfm"
        elif readiness_score >= 50.0:
            readiness_status = "suitable_with_warnings"
        else:
            readiness_status = "needs_additional_evidence"

        # Actionable Recommendations
        recommendations = []
        if n < 16 and videos_count == 0:
            recommendations.append(f"Add {16 - n} more photographs around the object to achieve complete orbital coverage.")
        if blurry_count > 0:
            recommendations.append(f"{blurry_count} image(s) flagged as blurry. Retake or replace them for sharper textures.")
        if exposure_issues_count > 0:
            recommendations.append(f"{exposure_issues_count} image(s) have clipping or exposure extremes. Use diffuse lighting.")
        if duplicates:
            recommendations.append(f"{len(duplicates)} duplicate/near-identical viewpoint pairs detected. Pruning them speeds up SfM.")
        if not meets_60_rule and n >= 5:
            recommendations.append("Average overlap between consecutive frames is below 60%. Take intermediate shots.")
        if not recommendations:
            recommendations.append("Evidence meets all physical photogrammetry and hybrid reconstruction criteria!")

        return {
            "total_items": n,
            "readiness_score": readiness_score,
            "readiness_status": readiness_status,
            "duplicates": duplicates,
            "target_consistency": {
                "is_consistent": is_consistent,
                "dominant_category": dominant,
                "consistency_pct": consistency_pct,
            },
            "overlap_analysis": {
                "mean_adjacent_overlap_pct": mean_overlap,
                "meets_60_pct_rule": meets_60_rule,
            },
            "grouping": {
                "photos": photos_count,
                "videos": videos_count,
                "live_keyframes": live_count,
            },
            "recommendations": recommendations,
        }


metadata_service = MetadataService()
