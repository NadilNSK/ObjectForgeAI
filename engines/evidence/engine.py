"""
engines/evidence/engine.py

Unified Evidence Analysis and Capture Guidance Coordinator Engine for ObjectForge AI.
Coordinates ingestion validation, deep photometric/sharpness quality analysis,
multi-image duplicate detection, geometric RANSAC feature covisibility graph construction,
object-aware capture guidance, and reconstruction readiness assessment.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Union, Dict, Any

import cv2
import numpy as np

from packages.contracts.interfaces import EvidenceAnalyzer
from packages.contracts.enums import (
    CaptureQualityProfile,
    ObjectCategory,
    MaterialType,
    ReadinessStatus,
    ReconstructionReadinessMode,
)
from packages.contracts.models import (
    EvidenceItem,
    EvidenceCollection,
    EvidenceQualityReport,
    EvidenceIngestionReport,
    MultiImageAnalysisReport,
    CaptureGuidanceReport,
    ReconstructionReadinessReport,
    UnifiedEvidenceReport,
    PairwiseMatch,
)

from engines.evidence.ingestion import EvidenceIngestor, SUPPORTED_IMAGE_EXTS, SUPPORTED_VIDEO_EXTS
from engines.evidence.quality_analyzer import EvidenceQualityAnalyzer
from engines.evidence.multi_image import MultiImageAnalyzer
from engines.evidence.guidance_engine import IntelligentGuidanceEngine
from engines.evidence.readiness_assessor import ReadinessAssessor


class UnifiedEvidenceEngine(EvidenceAnalyzer):
    """Unified master engine for evidence ingestion, quality audit, covisibility graphs, and guidance."""

    def __init__(
        self,
        default_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        device: str = "cpu",
    ):
        self.default_profile = default_profile
        self.device = device

        self.ingestor = EvidenceIngestor()
        self.quality_analyzer = EvidenceQualityAnalyzer()
        self.multi_analyzer = MultiImageAnalyzer()
        self.guidance_engine = IntelligentGuidanceEngine(default_profile=default_profile)
        self.readiness_assessor = ReadinessAssessor()

    @property
    def engine_id(self) -> str:
        """Unique identifier for this engine implementation."""
        return "unified_evidence_engine"

    @property
    def version(self) -> str:
        """Semantic version of the engine."""
        return "1.0.0"

    def is_available(self) -> bool:
        """Check whether runtime dependencies are ready."""
        return True

    # -------------------------------------------------------------------------
    # EvidenceAnalyzer abstract interface implementation
    # -------------------------------------------------------------------------

    def analyze_item(self, evidence: EvidenceItem) -> EvidenceQualityReport:
        """Evaluate technical quality of a single EvidenceItem."""
        return self.quality_analyzer.analyze_item(evidence)

    def analyze_collection(self, collection: EvidenceCollection) -> List[EvidenceQualityReport]:
        """Batch-evaluate quality across an EvidenceCollection."""
        return self.quality_analyzer.analyze_collection(collection)

    # -------------------------------------------------------------------------
    # Comprehensive Master Analysis Pipeline
    # -------------------------------------------------------------------------

    def analyze(
        self,
        input_target: Union[str, Path, List[Union[str, Path]]],
        profile: Optional[CaptureQualityProfile] = None,
        target_object_label: str = "object",
        output_dir: Optional[Union[str, Path]] = None,
        video_sample_interval_sec: float = 1.0,
    ) -> UnifiedEvidenceReport:
        """Run complete evidence analysis pipeline on a file, directory, or list of files."""
        prof = profile or self.default_profile
        out_path = Path(output_dir).resolve() if output_dir else None
        if out_path:
            out_path.mkdir(parents=True, exist_ok=True)

        # 1. Ingestion Audit
        image_paths: List[Path] = []
        is_video_input = False
        video_temp_frames_dir: Optional[Path] = None

        if isinstance(input_target, (list, tuple)):
            ingestion_rep = self.ingestor.ingest_files(list(input_target))
            image_paths = [Path(item.file_path) for item in ingestion_rep.items if item.is_valid and not item.is_video]
        else:
            p = Path(input_target).resolve()
            if p.is_dir():
                ingestion_rep = self.ingestor.ingest_directory(p)
                image_paths = [Path(item.file_path) for item in ingestion_rep.items if item.is_valid and not item.is_video]
            elif p.is_file():
                ext = p.suffix.lower()
                if ext in SUPPORTED_VIDEO_EXTS:
                    is_video_input = True
                    # Ingest video file
                    video_item_rep = self.ingestor.validate_file(p, item_id="ev_video_001")
                    ingestion_rep = EvidenceIngestionReport(
                        total_files_inspected=1,
                        valid_files_count=1 if video_item_rep.is_valid else 0,
                        corrupted_files_count=1 if video_item_rep.is_corrupted else 0,
                        rejected_files_count=1 if video_item_rep.exceeds_limits else 0,
                        items=[video_item_rep],
                    )
                    # Sample frames from video
                    if video_item_rep.is_valid:
                        video_temp_frames_dir = (out_path or Path("artifacts/phase01c4/temp_frames")) / "video_frames"
                        video_temp_frames_dir.mkdir(parents=True, exist_ok=True)
                        image_paths = self._extract_video_frames(p, video_temp_frames_dir, video_sample_interval_sec)
                else:
                    item_rep = self.ingestor.validate_file(p, item_id="ev_0001")
                    ingestion_rep = EvidenceIngestionReport(
                        total_files_inspected=1,
                        valid_files_count=1 if item_rep.is_valid else 0,
                        corrupted_files_count=1 if item_rep.is_corrupted else 0,
                        rejected_files_count=1 if item_rep.exceeds_limits else 0,
                        items=[item_rep],
                    )
                    if item_rep.is_valid:
                        image_paths = [p]
            else:
                ingestion_rep = EvidenceIngestionReport(
                    total_files_inspected=0,
                    valid_files_count=0,
                    corrupted_files_count=0,
                    rejected_files_count=0,
                    items=[],
                )

        # 2. Quality Analysis
        quality_reports: List[EvidenceQualityReport] = []
        for idx, img_p in enumerate(image_paths):
            eid = f"ev_{idx+1:04d}_{img_p.stem}"
            q_rep = self.quality_analyzer.analyze_file(img_p, evidence_id=eid)
            quality_reports.append(q_rep)

        # 3. Multi-Image Relationship Analysis
        multi_rep: Optional[MultiImageAnalysisReport] = None
        pairwise_matches: List[PairwiseMatch] = []

        if len(image_paths) >= 2:
            img_ids = [f"frame_{idx+1:03d}_{p.stem}" for idx, p in enumerate(image_paths)]
            multi_rep, pairwise_matches = self.multi_analyzer.analyze_collection(image_paths, image_ids=img_ids)

            # Generate and save connectivity graph plot
            if out_path and multi_rep.connectivity_graph:
                graph_plot_path = out_path / "connectivity_graph.png"
                self.multi_analyzer.plot_connectivity_graph(
                    image_ids=img_ids,
                    pairwise_matches=pairwise_matches,
                    graph_report=multi_rep.connectivity_graph,
                    output_path=graph_plot_path,
                )

        # 4. Object-Aware Capture Guidance
        # Estimate aspect ratio from primary image if available
        aspect_ratio = 1.0
        if image_paths:
            try:
                first_img = cv2.imread(str(image_paths[0]), cv2.IMREAD_UNCHANGED)
                if first_img is not None:
                    h, w = first_img.shape[:2]
                    aspect_ratio = float(w / h) if h > 0 else 1.0
            except Exception:
                pass

        guidance_rep = self.guidance_engine.generate_guidance_report(
            profile=prof,
            target_object_label=target_object_label,
            detected_category=ObjectCategory.UNKNOWN,
            aspect_ratio=aspect_ratio,
        )

        # 5. Reconstruction Readiness Assessment
        readiness_rep = self.readiness_assessor.assess_readiness(
            ingestion_report=ingestion_rep,
            quality_reports=quality_reports,
            multi_image_report=multi_rep,
        )

        # 6. Master Unified Report
        report_id = f"unif_ev_{uuid.uuid4().hex[:8]}"
        unified_report = UnifiedEvidenceReport(
            id=report_id,
            project_id="ObjectForgeAI",
            created_at=datetime.now(timezone.utc),
            ingestion=ingestion_rep,
            quality_reports=quality_reports,
            multi_image=multi_rep,
            guidance=guidance_rep,
            readiness=readiness_rep,
        )

        # 7. Write Reports to Disk if Output Directory Provided
        if out_path:
            self._save_artifacts(out_path, unified_report, pairwise_matches)

        return unified_report

    def _extract_video_frames(
        self,
        video_path: Path,
        frames_dir: Path,
        interval_sec: float = 1.0,
    ) -> List[Path]:
        """Extract keyframes from a video file at a specified time interval."""
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0

        frame_step = max(1, int(round(fps * interval_sec)))
        saved_paths: List[Path] = []
        frame_idx = 0
        saved_idx = 0

        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            if frame_idx % frame_step == 0:
                frame_filename = frames_dir / f"frame_{saved_idx+1:04d}.jpg"
                cv2.imwrite(str(frame_filename), frame)
                saved_paths.append(frame_filename)
                saved_idx += 1

            frame_idx += 1

        cap.release()
        return saved_paths

    def _save_artifacts(
        self,
        out_path: Path,
        unified: UnifiedEvidenceReport,
        pairwise_matches: List[PairwiseMatch],
    ) -> None:
        """Write all individual JSON contract artifacts to destination directory."""
        # 1. Master report
        with open(out_path / "unified_evidence_report.json", "w", encoding="utf-8") as f:
            f.write(unified.model_dump_json(indent=2))

        # 2. Ingestion report
        with open(out_path / "evidence_ingestion_report.json", "w", encoding="utf-8") as f:
            f.write(unified.ingestion.model_dump_json(indent=2))

        # 3. Quality reports
        q_dicts = [q.model_dump() for q in unified.quality_reports]
        with open(out_path / "evidence_quality_report.json", "w", encoding="utf-8") as f:
            json.dump(q_dicts, f, indent=2, default=str)

        # 4. Multi-image analysis report
        if unified.multi_image:
            with open(out_path / "multi_image_analysis.json", "w", encoding="utf-8") as f:
                f.write(unified.multi_image.model_dump_json(indent=2))

        # 5. Capture guidance report
        with open(out_path / "capture_guidance_report.json", "w", encoding="utf-8") as f:
            f.write(unified.guidance.model_dump_json(indent=2))

        # 6. Readiness assessment report
        with open(out_path / "readiness_assessment.json", "w", encoding="utf-8") as f:
            f.write(unified.readiness.model_dump_json(indent=2))
