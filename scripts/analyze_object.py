"""
scripts/analyze_object.py

ObjectForge AI — CLI Tool for Object Recognition and Semantic Understanding.
Executes 2D detection, open-vocabulary querying, target selection, component decomposition,
photometric characteristic analysis, and tailored capture guidance generation.
"""

import argparse
import json
import logging
import os
import shutil
import sys
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engines.vision.factory import VisionEngineFactory
from packages.contracts.enums import ObjectCategory, SelectionMode
from packages.contracts.models import (
    CaptureRecommendation,
    ObjectAnalysis,
    ObjectComponent,
    ObjectDetection,
    TargetSelection,
    VisionInferenceResult,
)

logger = logging.getLogger("ObjectForge.AnalyzeObjectCLI")


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Intelligent Object Recognition & Semantic Understanding CLI"
    )
    parser.add_argument(
        "--input",
        type=str,
        required=True,
        help="Path to input photograph (or comma-separated list of photographs for batch).",
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Directory to save generated analysis artifacts.",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
        choices=["cpu", "cuda", "auto"],
        help="Execution device ('cpu', 'cuda', or 'auto'). Default: cpu.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="yolov8s-worldv2",
        choices=["yolov8s-worldv2", "yolov8n"],
        help="Model checkpoint to use. Default: yolov8s-worldv2 (supports open-vocabulary).",
    )
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Optional comma-separated open-vocabulary queries (e.g. 'flashlight,lens,strap').",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.15,
        help="Confidence threshold for object detection [0.0, 1.0]. Default: 0.15.",
    )
    parser.add_argument(
        "--target-id",
        type=str,
        default=None,
        help="Explicit detection ID to select as primary target.",
    )
    parser.add_argument(
        "--target-bbox",
        type=str,
        default=None,
        help="Manual normalized bounding box as 'ymin,xmin,ymax,xmax' in [0.0, 1.0].",
    )
    parser.add_argument(
        "--quality-profile",
        type=str,
        default="standard",
        choices=["quick", "standard", "professional"],
        help="Reconstruction quality profile. Default: standard.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose debug logging.",
    )
    return parser.parse_args()


def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def draw_overlay(
    image_path: Path,
    detections: List[ObjectDetection],
    target_detection: Optional[ObjectDetection],
    components: List[ObjectComponent],
    output_path: Path,
):
    """Generates an annotated inspection image with bounding boxes, labels, and confidence tags."""
    img_bgr = cv2.imread(str(image_path))
    if img_bgr is None:
        return

    h, w = img_bgr.shape[:2]

    # Draw non-target detections in cyan / amber
    for det in detections:
        if target_detection and det.id == target_detection.id:
            continue  # Draw target last on top

        ymin, xmin, ymax, xmax = det.bounding_box_2d
        x1, y1 = max(0, int(xmin * w)), max(0, int(ymin * h))
        x2, y2 = min(w, int(xmax * w)), min(h, int(ymax * h))

        cv2.rectangle(img_bgr, (x1, y1), (x2, y2), (255, 200, 0), 2)  # Amber
        text = f"{det.label} {det.confidence:.2f}"
        cv2.putText(
            img_bgr,
            text,
            (x1, max(20, y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 200, 0),
            1,
            cv2.LINE_AA,
        )

    # Draw detected components in magenta
    for comp in components:
        if comp.bounding_box_2d and comp.status.value == "detected":
            c_ymin, c_xmin, c_ymax, c_xmax = comp.bounding_box_2d
            cx1, cy1 = max(0, int(c_xmin * w)), max(0, int(c_ymin * h))
            cx2, cy2 = min(w, int(c_xmax * w)), min(h, int(c_ymax * h))

            cv2.rectangle(img_bgr, (cx1, cy1), (cx2, cy2), (255, 0, 255), 1)  # Magenta
            cv2.putText(
                img_bgr,
                f"[{comp.name}]",
                (cx1, min(h - 5, cy2 + 14)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 0, 255),
                1,
                cv2.LINE_AA,
            )

    # Draw target detection in bright lime green with thick border
    if target_detection:
        ymin, xmin, ymax, xmax = target_detection.bounding_box_2d
        x1, y1 = max(0, int(xmin * w)), max(0, int(ymin * h))
        x2, y2 = min(w, int(xmax * w)), min(h, int(ymax * h))

        cv2.rectangle(img_bgr, (x1, y1), (x2, y2), (0, 255, 0), 3)  # Bright Green

        header = f"TARGET: {target_detection.label.upper()} ({target_detection.confidence:.2f}) - {target_detection.category.value}"
        (tw, th), _ = cv2.getTextSize(header, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(img_bgr, (x1, max(0, y1 - th - 8)), (x1 + tw + 8, y1), (0, 255, 0), -1)
        cv2.putText(
            img_bgr,
            header,
            (x1 + 4, max(th + 2, y1 - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), img_bgr)
    logger.info(f"Saved annotated preview overlay: {output_path}")


def analyze_single_image(
    image_path: Path,
    output_dir: Path,
    device: str,
    model_name: str,
    query: Optional[str],
    confidence: float,
    target_id: Optional[str],
    target_bbox: Optional[Tuple[float, float, float, float]],
    quality_profile: str,
) -> int:
    """Performs full vision recognition pipeline on a single image."""
    t_start = time.time()
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Analyzing image: {image_path} (Output: {output_dir})")
    execution_events: List[Dict[str, Any]] = []

    def log_event(event_name: str, details: Any):
        execution_events.append({"timestamp": time.time() - t_start, "event": event_name, "details": details})

    log_event("pipeline_start", {"image": str(image_path), "device": device, "model": model_name})

    # Copy original image to output preview
    preview_path = output_dir / "original_preview.png"
    shutil.copy2(image_path, preview_path)
    log_event("preview_copied", str(preview_path))

    with Image.open(image_path) as img:
        img_w, img_h = img.size

    # Initialize vision subsystems via factory
    t_load_0 = time.time()
    model_manager = VisionEngineFactory.create_model_manager(default_device=device)
    actual_device = model_manager.get_supported_device(device)

    detector = VisionEngineFactory.create_detector(model_manager=model_manager, device=actual_device)
    target_selector = VisionEngineFactory.create_target_selector()
    understanding_engine = VisionEngineFactory.create_understanding_engine(model_manager=model_manager, device=actual_device)
    guidance_gen = VisionEngineFactory.create_guidance_generator()
    load_duration = time.time() - t_load_0
    log_event("models_initialized", {"duration_s": load_duration, "actual_device": actual_device})

    # Step 1: Execute 2D Object Detection
    t_det_0 = time.time()
    detections = detector.detect_from_path(
        image_path=image_path,
        confidence_threshold=confidence,
        text_prompt=query,
        evidence_id=f"ev_{image_path.stem}",
    )
    det_duration = time.time() - t_det_0
    log_event("detection_complete", {"count": len(detections), "duration_s": det_duration})

    # Step 2: Target Selection (Manual or Suggestion)
    target_det, target_sel = target_selector.select_target(
        detections=detections,
        target_id=target_id,
        manual_bbox=target_bbox,
        user_label=query.split(",")[0].strip() if query else None,
    )
    log_event("target_selection_complete", {
        "selected_id": target_sel.selected_detection_id,
        "mode": target_sel.selection_mode.value,
        "label": target_det.label if target_det else None,
    })

    # Step 3: Deep Semantic Understanding (if target identified)
    object_analysis: Optional[ObjectAnalysis] = None
    components: List[ObjectComponent] = []
    capture_recs: List[CaptureRecommendation] = []
    und_duration = 0.0

    if target_det:
        t_und_0 = time.time()
        object_analysis = understanding_engine.analyze_from_path(image_path, target_det)
        und_duration = time.time() - t_und_0
        components = object_analysis.components

        # Step 4: Object-Specific Capture Guidance
        capture_recs = guidance_gen.generate_guidance(
            object_analysis=object_analysis,
            target_detection=target_det,
            characteristics=object_analysis.characteristics,
        )
        log_event("understanding_complete", {
            "category": object_analysis.detected_category.value,
            "components_count": len(components),
            "recommendations_count": len(capture_recs),
            "duration_s": und_duration,
        })
    else:
        logger.warning("No target object resolved; skipping detailed semantic understanding.")

    # Step 5: Visual Verification Overlay
    overlay_path = output_dir / "detections_overlay.png"
    draw_overlay(
        image_path=image_path,
        detections=detections,
        target_detection=target_det,
        components=components,
        output_path=overlay_path,
    )
    log_event("overlay_generated", str(overlay_path))

    # Step 6: Export Structured Contracts to JSON
    total_duration = time.time() - t_start

    # detections.json
    with open(output_dir / "detections.json", "w", encoding="utf-8") as f:
        json.dump([d.model_dump(mode="json") for d in detections], f, indent=2)

    # object_analysis.json
    with open(output_dir / "object_analysis.json", "w", encoding="utf-8") as f:
        if object_analysis:
            json.dump(object_analysis.model_dump(mode="json"), f, indent=2)
        else:
            json.dump({"status": "no_target_resolved"}, f, indent=2)

    # component_analysis.json
    with open(output_dir / "component_analysis.json", "w", encoding="utf-8") as f:
        json.dump([c.model_dump(mode="json") for c in components], f, indent=2)

    # capture_recommendations.json
    with open(output_dir / "capture_recommendations.json", "w", encoding="utf-8") as f:
        json.dump([r.model_dump(mode="json") for r in capture_recs], f, indent=2)

    # inference_metrics.json
    metrics = {
        "image_path": str(image_path),
        "image_dimensions": [img_w, img_h],
        "model_name": model_name,
        "requested_device": device,
        "actual_device": actual_device,
        "timing": {
            "model_initialization_seconds": round(load_duration, 4),
            "detection_seconds": round(det_duration, 4),
            "understanding_seconds": round(und_duration, 4),
            "total_execution_seconds": round(total_duration, 4),
        },
        "detections_count": len(detections),
        "target_resolved": target_det is not None,
        "target_label": target_det.label if target_det else None,
        "target_category": target_det.category.value if target_det else None,
        "target_confidence": target_det.confidence if target_det else None,
        "quality_profile": quality_profile,
    }
    with open(output_dir / "inference_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    # execution_log.json
    with open(output_dir / "execution_log.json", "w", encoding="utf-8") as f:
        json.dump({
            "status": "COMPLETED",
            "exit_code": 0,
            "events": execution_events,
            "total_duration_seconds": round(total_duration, 4),
        }, f, indent=2)

    logger.info(f"Analysis successfully completed in {total_duration:.2f}s! Artifacts in: {output_dir}")
    return 0


def main():
    args = parse_args()
    setup_logging(args.verbose)

    input_paths = [p.strip() for p in args.input.split(",") if p.strip()]
    if not input_paths:
        logger.error("No valid input image paths supplied.")
        sys.exit(1)

    manual_bbox = None
    if args.target_bbox:
        try:
            parts = [float(x.strip()) for x in args.target_bbox.split(",")]
            if len(parts) != 4:
                raise ValueError("Must provide 4 float values: ymin,xmin,ymax,xmax")
            manual_bbox = tuple(parts)
        except Exception as e:
            logger.error(f"Failed to parse --target-bbox '{args.target_bbox}': {e}")
            sys.exit(1)

    base_out = Path(args.output)

    if len(input_paths) == 1:
        # Single image
        p = Path(input_paths[0])
        exit_code = analyze_single_image(
            image_path=p,
            output_dir=base_out,
            device=args.device,
            model_name=args.model,
            query=args.query,
            confidence=args.confidence,
            target_id=args.target_id,
            target_bbox=manual_bbox,
            quality_profile=args.quality_profile,
        )
        sys.exit(exit_code)
    else:
        # Batch analysis
        logger.info(f"Executing batch analysis on {len(input_paths)} images...")
        failed_count = 0
        for idx, p_str in enumerate(input_paths):
            p = Path(p_str)
            sub_out = base_out / p.stem
            code = analyze_single_image(
                image_path=p,
                output_dir=sub_out,
                device=args.device,
                model_name=args.model,
                query=args.query,
                confidence=args.confidence,
                target_id=args.target_id,
                target_bbox=manual_bbox,
                quality_profile=args.quality_profile,
            )
            if code != 0:
                failed_count += 1

        sys.exit(1 if failed_count > 0 else 0)


if __name__ == "__main__":
    main()
