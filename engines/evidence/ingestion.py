"""
engines/evidence/ingestion.py

Evidence Ingestion Subsystem for ObjectForge AI.
Validates formats, integrity, dimensions, color channels, EXIF orientation,
video stream metadata, and resource limits without mutating original evidence files.
"""

import os
from pathlib import Path
from typing import List, Optional, Union, Dict, Any
import cv2
from PIL import Image, ExifTags

from packages.contracts.models import (
    EvidenceIngestionItemReport,
    EvidenceIngestionReport,
    EvidenceItem,
)
from packages.contracts.enums import InputModality, ContractVersion

# Supported file formats
SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
SUPPORTED_VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv"}

# Resource limits
MAX_FILE_SIZE_BYTES = 200 * 1024 * 1024  # 200 MB
MIN_IMAGE_DIM = 32                       # 32 pixels minimum
MAX_IMAGE_DIM = 16384                    # 16K pixels maximum


class EvidenceIngestor:
    """Validates and audits raw input evidence files while strictly preserving original files."""

    def __init__(
        self,
        max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
        min_image_dim: int = MIN_IMAGE_DIM,
        max_image_dim: int = MAX_IMAGE_DIM,
    ):
        self.max_file_size_bytes = max_file_size_bytes
        self.min_image_dim = min_image_dim
        self.max_image_dim = max_image_dim

    def validate_file(self, file_path: Union[str, Path], item_id: Optional[str] = None) -> EvidenceIngestionItemReport:
        """Validate a single image or video file for format, integrity, and dimensions."""
        p = Path(file_path).resolve()
        evidence_id = item_id or f"ev_{p.stem}"
        ext = p.suffix.lower()

        # Check existence
        if not p.exists() or not p.is_file():
            return EvidenceIngestionItemReport(
                evidence_id=evidence_id,
                file_path=str(p),
                is_valid=False,
                file_format=ext.lstrip("."),
                file_size_bytes=0,
                is_corrupted=True,
                warnings=[f"File does not exist or is not a regular file: {p}"],
            )

        file_size = p.stat().st_size
        if file_size == 0:
            return EvidenceIngestionItemReport(
                evidence_id=evidence_id,
                file_path=str(p),
                is_valid=False,
                file_format=ext.lstrip("."),
                file_size_bytes=0,
                is_corrupted=True,
                warnings=["File is empty (0 bytes)."],
            )

        exceeds_limits = False
        warnings: List[str] = []

        if file_size > self.max_file_size_bytes:
            exceeds_limits = True
            warnings.append(
                f"File size ({file_size / (1024*1024):.1f} MB) exceeds maximum allowed limit ({self.max_file_size_bytes / (1024*1024):.1f} MB)."
            )

        is_video = ext in SUPPORTED_VIDEO_EXTS
        is_image = ext in SUPPORTED_IMAGE_EXTS

        if not is_video and not is_image:
            return EvidenceIngestionItemReport(
                evidence_id=evidence_id,
                file_path=str(p),
                is_valid=False,
                file_format=ext.lstrip("."),
                file_size_bytes=file_size,
                exceeds_limits=exceeds_limits,
                is_corrupted=False,
                warnings=[f"Unsupported file format: {ext}"],
            )

        if is_video:
            return self._validate_video(p, evidence_id, ext, file_size, exceeds_limits, warnings)
        else:
            return self._validate_image(p, evidence_id, ext, file_size, exceeds_limits, warnings)

    def _validate_image(
        self,
        p: Path,
        evidence_id: str,
        ext: str,
        file_size: int,
        exceeds_limits: bool,
        warnings: List[str],
    ) -> EvidenceIngestionItemReport:
        width = 0
        height = 0
        channels = 0
        orientation_exif: Optional[int] = None
        is_corrupted = False

        # Attempt PIL decode to read dimensions and EXIF
        try:
            with Image.open(p) as img:
                img.verify()  # Fast integrity check
            # Reopen for metadata inspection since verify() closes/invalidates the image
            with Image.open(p) as img:
                width, height = img.size
                mode = img.mode
                if mode in ("RGB", "YCbCr", "LAB", "HSV"):
                    channels = 3
                elif mode in ("RGBA", "CMYK"):
                    channels = 4
                elif mode in ("L", "1"):
                    channels = 1
                else:
                    channels = 3

                # EXIF orientation tag
                try:
                    exif = img.getexif()
                    if exif:
                        orientation_exif = exif.get(0x0112)  # 274 is orientation tag
                except Exception:
                    pass
        except Exception as e:
            is_corrupted = True
            warnings.append(f"Image verification failed: {e}")

        # Secondary OpenCV decode validation to ensure CV pipeline can read it
        if not is_corrupted:
            try:
                cv_img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
                if cv_img is None:
                    is_corrupted = True
                    warnings.append("OpenCV decode returned None (corrupted stream or unsupported compression).")
                else:
                    h, w = cv_img.shape[:2]
                    width = w
                    height = h
                    channels = 1 if cv_img.ndim == 2 else cv_img.shape[2]
            except Exception as e:
                is_corrupted = True
                warnings.append(f"OpenCV decode exception: {e}")

        # Dimension checks
        if width < self.min_image_dim or height < self.min_image_dim:
            exceeds_limits = True
            warnings.append(f"Resolution ({width}x{height}) is below minimum limit ({self.min_image_dim}x{self.min_image_dim}).")

        if width > self.max_image_dim or height > self.max_image_dim:
            exceeds_limits = True
            warnings.append(f"Resolution ({width}x{height}) exceeds maximum limit ({self.max_image_dim}x{self.max_image_dim}).")

        is_valid = (not is_corrupted) and (not exceeds_limits)

        return EvidenceIngestionItemReport(
            evidence_id=evidence_id,
            file_path=str(p),
            is_valid=is_valid,
            file_format=ext.lstrip("."),
            file_size_bytes=file_size,
            width=width,
            height=height,
            channels=channels,
            orientation_exif=orientation_exif,
            is_corrupted=is_corrupted,
            is_video=False,
            video_metadata=None,
            exceeds_limits=exceeds_limits,
            warnings=warnings,
        )

    def _validate_video(
        self,
        p: Path,
        evidence_id: str,
        ext: str,
        file_size: int,
        exceeds_limits: bool,
        warnings: List[str],
    ) -> EvidenceIngestionItemReport:
        width = 0
        height = 0
        channels = 3
        is_corrupted = False
        video_metadata: Optional[Dict[str, Any]] = None

        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            is_corrupted = True
            warnings.append("Could not open video stream (unsupported codec or corrupted file).")
        else:
            try:
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = float(cap.get(cv2.CAP_PROP_FPS))
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC))
                fourcc = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)])
                duration_sec = (frame_count / fps) if fps > 0 else 0.0

                # Test-read first frame
                ret, frame = cap.read()
                if not ret or frame is None:
                    is_corrupted = True
                    warnings.append("Failed to decode initial frame from video stream.")
                else:
                    channels = 1 if frame.ndim == 2 else frame.shape[2]

                video_metadata = {
                    "width": width,
                    "height": height,
                    "fps": round(fps, 2),
                    "frame_count": frame_count,
                    "duration_seconds": round(duration_sec, 2),
                    "fourcc": fourcc,
                }
            except Exception as e:
                is_corrupted = True
                warnings.append(f"Error reading video metadata: {e}")
            finally:
                cap.release()

        # Dimension checks
        if width < self.min_image_dim or height < self.min_image_dim:
            exceeds_limits = True
            warnings.append(f"Video resolution ({width}x{height}) is below minimum limit ({self.min_image_dim}x{self.min_image_dim}).")

        is_valid = (not is_corrupted) and (not exceeds_limits)

        return EvidenceIngestionItemReport(
            evidence_id=evidence_id,
            file_path=str(p),
            is_valid=is_valid,
            file_format=ext.lstrip("."),
            file_size_bytes=file_size,
            width=width,
            height=height,
            channels=channels,
            orientation_exif=None,
            is_corrupted=is_corrupted,
            is_video=True,
            video_metadata=video_metadata,
            exceeds_limits=exceeds_limits,
            warnings=warnings,
        )

    def ingest_files(self, file_paths: List[Union[str, Path]]) -> EvidenceIngestionReport:
        """Validate a collection of file paths and return a consolidated report."""
        items: List[EvidenceIngestionItemReport] = []
        valid_count = 0
        corrupt_count = 0
        rejected_count = 0

        for idx, fp in enumerate(file_paths):
            item_id = f"ev_{idx+1:04d}"
            rep = self.validate_file(fp, item_id=item_id)
            items.append(rep)
            if rep.is_valid:
                valid_count += 1
            elif rep.is_corrupted:
                corrupt_count += 1
            elif rep.exceeds_limits or not rep.is_valid:
                rejected_count += 1

        return EvidenceIngestionReport(
            total_files_inspected=len(items),
            valid_files_count=valid_count,
            corrupted_files_count=corrupt_count,
            rejected_files_count=rejected_count,
            items=items,
        )

    def ingest_directory(self, dir_path: Union[str, Path], recursive: bool = False) -> EvidenceIngestionReport:
        """Discover and validate all image and video files in a directory."""
        p = Path(dir_path).resolve()
        if not p.exists() or not p.is_dir():
            return EvidenceIngestionReport(
                total_files_inspected=0,
                valid_files_count=0,
                corrupted_files_count=0,
                rejected_files_count=0,
                items=[],
            )

        supported_exts = SUPPORTED_IMAGE_EXTS | SUPPORTED_VIDEO_EXTS
        pattern = "**/*" if recursive else "*"
        all_files = [f for f in p.glob(pattern) if f.is_file() and f.suffix.lower() in supported_exts]
        # Sort naturally by filename
        all_files.sort(key=lambda x: x.name)

        return self.ingest_files(all_files)
