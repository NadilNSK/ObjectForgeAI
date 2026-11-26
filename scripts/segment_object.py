"""
scripts/segment_object.py

ObjectForge AI — CLI Tool for Intelligent Object Segmentation & Foreground Extraction.
Executes promptable segmentation (box, positive/negative points, combined), candidate ranking,
thin-structure safeguarding, soft boundary alpha matting, mask-aware semantic analysis,
and interactive revision tracking.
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

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
    QualityRating,
    InputModality,
)
from packages.contracts.models import (
    EvidenceItem,
    ObjectDetection,
    SegmentationPrompt,
    SegmentationResult,
)
from engines.segmentation.factory import SegmentationEngineFactory
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.mask_editor import MaskEditor
from engines.segmentation.alpha_matting import AlphaMattingEngine
from engines.segmentation.foreground_extractor import ForegroundExtractor
from engines.vision.characteristic_analyzer import CharacteristicAnalyzer

logger = logging.getLogger("ObjectForge.SegmentObjectCLI")


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Intelligent Object Segmentation & Foreground Extraction CLI"
    )
    parser.add_argument(
        "--input",
        type=str,
        required=True,
        help="Path to input photograph.",
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Directory to save generated segmentation artifacts.",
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
        default="fastsam-s",
        choices=["fastsam-s", "fastsam-x", "sam2.1-t", "grabcut_classic"],
        help="Segmentation model checkpoint. Default: fastsam-s.",
    )
    parser.add_argument(
        "--auto-select-engine",
        action="store_true",
        default=False,
        help="Use AdaptiveSegmentationPlanner to automatically select optimal engine and parameters.",
    )
    parser.add_argument(
        "--high-resolution",
        action="store_true",
        default=False,
        help="Enable context-padded crop refinement for high boundary fidelity.",
    )
    parser.add_argument(
        "--compare-models",
        action="store_true",
        default=False,
        help="Execute comparative evaluation across FastSAM, SAM 2.1 Tiny, and GrabCut, generating side-by-side artifacts.",
    )
    parser.add_argument(
        "--reference-mask",
        type=str,
        default=None,
        help="Path to reference ground truth mask for objective IoU/Dice benchmarking (alias to --ground-truth).",
    )
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Optional text prompt (e.g. 'flashlight').",
    )
    parser.add_argument(
        "--bbox",
        type=str,
        default=None,
        help="Bounding box prompt as ymin,xmin,ymax,xmax (normalized floats or pixel ints).",
    )
    parser.add_argument(
        "--positive-point",
        action="append",
        type=str,
        default=None,
        help="Positive (foreground) point prompt as 'y,x' (can be specified multiple times).",
    )
    parser.add_argument(
        "--negative-point",
        action="append",
        type=str,
        default=None,
        help="Negative (background) point prompt as 'y,x' (can be specified multiple times).",
    )
    parser.add_argument(
        "--candidate-id",
        type=int,
        default=0,
        help="Index of candidate mask to select (default: 0).",
    )
    parser.add_argument(
        "--quality-profile",
        type=str,
        default="standard",
        choices=["quick", "standard", "professional"],
        help="Quality profile (controls resolution and iterations). Default: standard.",
    )
    parser.add_argument(
        "--preserve-components",
        action="store_true",
        default=True,
        help="Safeguard thin structures (straps, clips, chair legs, laces). Default: True.",
    )
    parser.add_argument(
        "--alpha-matting",
        action="store_true",
        default=False,
        help="Apply soft boundary alpha matting via guided filtering.",
    )
    parser.add_argument(
        "--interactive-edit",
        action="append",
        type=str,
        default=None,
        help="Interactive edit operation e.g. 'fill_holes', 'filter_noise:50', 'brush_add:y,x,r', 'brush_remove:y,x,r'.",
    )
    parser.add_argument(
        "--ground-truth",
        type=str,
        default=None,
        help="Optional path to reference ground truth mask for objective IoU/Dice benchmarking.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed diagnostic logging.",
    )
    return parser.parse_args()


def parse_bbox_string(bbox_str: str, w: int, h: int) -> Tuple[Tuple[float, float, float, float], Tuple[int, int, int, int]]:
    parts = [float(p.strip()) for p in bbox_str.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Invalid bbox string '{bbox_str}'. Expected 4 comma-separated values: ymin,xmin,ymax,xmax.")

    # Check if normalized or pixel
    if all(0.0 <= p <= 1.0 for p in parts) and max(parts) <= 1.0:
        norm_box = (parts[0], parts[1], parts[2], parts[3])
        pixel_box = PromptManager.denormalize_box(norm_box, w, h)
    else:
        pixel_box = (int(round(parts[0])), int(round(parts[1])), int(round(parts[2])), int(round(parts[3])))
        norm_box = PromptManager.normalize_box(pixel_box, w, h)

    return norm_box, pixel_box


def parse_point_string(pt_str: str, w: int, h: int) -> Tuple[Tuple[float, float], Tuple[int, int]]:
    parts = [float(p.strip()) for p in pt_str.split(",")]
    if len(parts) != 2:
        raise ValueError(f"Invalid point string '{pt_str}'. Expected 2 comma-separated values: y,x.")

    if 0.0 <= parts[0] <= 1.0 and 0.0 <= parts[1] <= 1.0:
        norm_pt = (parts[0], parts[1])
        pixel_pt = PromptManager.denormalize_point(norm_pt, w, h)
    else:
        pixel_pt = (int(round(parts[0])), int(round(parts[1])))
        norm_pt = (float(pixel_pt[0]) / max(1, h), float(pixel_pt[1]) / max(1, w))

    return norm_pt, pixel_pt


def run_segmentation(args) -> SegmentationResult:
    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input image not found: {input_path}")

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Read image to obtain dimensions
    img_bgr = cv2.imread(str(input_path))
    if img_bgr is None:
        raise ValueError(f"Failed to read image at {input_path}")
    h, w = img_bgr.shape[:2]

    # Resolve prompts
    prompt_type = SegmentationPromptType.BOUNDING_BOX
    norm_bbox = None
    pixel_bbox = None
    points_norm: List[Tuple[float, float]] = []
    points_pixel: List[Tuple[int, int]] = []
    point_labels: List[int] = []

    if args.bbox:
        norm_bbox, pixel_bbox = parse_bbox_string(args.bbox, w, h)

    if args.positive_point:
        for pt_s in args.positive_point:
            n_pt, p_pt = parse_point_string(pt_s, w, h)
            points_norm.append(n_pt)
            points_pixel.append(p_pt)
            point_labels.append(1)

    if args.negative_point:
        for pt_s in args.negative_point:
            n_pt, p_pt = parse_point_string(pt_s, w, h)
            points_norm.append(n_pt)
            points_pixel.append(p_pt)
            point_labels.append(0)

    if norm_bbox and len(points_norm) > 0:
        prompt_type = SegmentationPromptType.COMBINED
    elif len(points_norm) > 0:
        prompt_type = SegmentationPromptType.POSITIVE_POINT
    elif norm_bbox:
        prompt_type = SegmentationPromptType.BOUNDING_BOX
    else:
        # Default prompt: central 70% box
        prompt_type = SegmentationPromptType.BOUNDING_BOX
        norm_bbox = (0.15, 0.15, 0.85, 0.85)
        pixel_bbox = PromptManager.denormalize_box(norm_bbox, w, h)

    prompt = SegmentationPrompt(
        prompt_type=prompt_type,
        bounding_box=norm_bbox,
        pixel_bounding_box=pixel_bbox,
        points=points_norm if points_norm else None,
        point_labels=point_labels if point_labels else None,
        pixel_points=points_pixel if points_pixel else None,
        text_query=args.query,
    )

    # Build evidence item
    evidence = EvidenceItem(
        id=f"ev_{uuid.uuid4().hex[:8]}",
        uri=str(input_path.as_posix()),
        filename=input_path.name,
        modality=InputModality.SINGLE_IMAGE,
        format=input_path.suffix.lstrip(".").lower(),
        width=w,
        height=h,
        file_size_bytes=input_path.stat().st_size,
        checksum_sha256="sha_seg_input",
    )

    # Instantiate segmenter
    quality_profile = CaptureQualityProfile(args.quality_profile)
    segmenter = SegmentationEngineFactory.create_segmenter(
        model_name=args.model,
        device=args.device,
        use_fallback=True,
    )

    logger.info(f"Executing segmentation using engine '{segmenter.engine_id}' on device '{args.device}'...")

    gt_path = Path(args.reference_mask or args.ground_truth) if (args.reference_mask or args.ground_truth) else None

    # Run inference
    result = segmenter.segment_prompt(
        evidence=evidence,
        prompt=prompt,
        output_dir=output_dir,
        quality_profile=quality_profile,
        candidate_index=args.candidate_id,
        enable_alpha_matting=args.alpha_matting,
        ground_truth_mask_path=gt_path,
        auto_select_engine=args.auto_select_engine,
        high_resolution=args.high_resolution if args.high_resolution else None,
        force_engine=args.model if not args.auto_select_engine else None,
    )

    # 4. Handle Interactive Edits if requested
    if args.interactive_edit and len(args.interactive_edit) > 0:
        logger.info(f"Applying {len(args.interactive_edit)} interactive edit operations...")
        editor = MaskEditor(initial_mask=cv2.imread(result.mask_uri, cv2.IMREAD_GRAYSCALE), cache_dir=output_dir / "revisions")

        for edit_cmd in args.interactive_edit:
            cmd_parts = edit_cmd.strip().split(":")
            action = cmd_parts[0].lower()

            if action == "fill_holes":
                max_area = int(cmd_parts[1]) if len(cmd_parts) > 1 else None
                editor.fill_holes(max_hole_area=max_area)
            elif action == "filter_noise":
                min_area = int(cmd_parts[1]) if len(cmd_parts) > 1 else 50
                editor.filter_noise(min_component_area_px=min_area)
            elif action in ("brush_add", "brush_remove"):
                mode = "add" if action == "brush_add" else "remove"
                coords = [int(c.strip()) for c in cmd_parts[1].split(",")]
                y, x, r = coords[0], coords[1], coords[2]
                editor.apply_brush(center_px=(y, x), radius_px=r, mode=mode)
            elif action == "reset":
                editor.reset_to_initial()

        # Update active mask with edited version
        edited_mask = editor.current_mask
        cv2.imwrite(result.mask_uri, edited_mask)

        # Re-extract foreground cutouts with edited mask
        ForegroundExtractor.extract(
            image_bgr=img_bgr,
            mask=edited_mask,
            output_dir=output_dir,
            base_name="foreground",
            apply_alpha_matting=args.alpha_matting,
        )

        # Update revisions
        result.revisions = editor.revisions

    # 5. Mask-Aware Semantic Analysis
    # Recalculates object characteristics strictly over the segmented foreground!
    char_analyzer = CharacteristicAnalyzer()
    active_mask = cv2.imread(result.mask_uri, cv2.IMREAD_GRAYSCALE)
    mask_bbox_norm = result.mask_artifact.bounding_box_normalized if result.mask_artifact else (0.0, 0.0, 1.0, 1.0)
    masked_chars = char_analyzer.analyze_crop(input_path, mask_bbox_norm, mask=active_mask)

    # Save mask_characteristics.json
    chars_json_path = output_dir / "mask_characteristics.json"
    with open(chars_json_path, "w", encoding="utf-8") as f:
        f.write(masked_chars.model_dump_json(indent=2))

    # Save mask_oriented_bbox.json
    if result.mask_artifact:
        oriented_json_path = output_dir / "mask_oriented_bbox.json"
        oriented_data = {
            "oriented_bounding_box": result.mask_artifact.oriented_bounding_box,
            "oriented_aspect_ratio": result.mask_artifact.oriented_aspect_ratio,
            "axis_aligned_aspect_ratio": masked_chars.axis_aligned_bbox_aspect_ratio,
            "foreground_pixel_aspect_ratio": masked_chars.foreground_pixel_aspect_ratio,
            "mask_derived": masked_chars.mask_derived,
            "background_contamination_risk": masked_chars.background_contamination_risk,
        }
        with open(oriented_json_path, "w", encoding="utf-8") as f:
            json.dump(oriented_data, f, indent=2)

    # Save segmentation_result.json
    res_json_path = output_dir / "segmentation_result.json"
    with open(res_json_path, "w", encoding="utf-8") as f:
        f.write(result.model_dump_json(indent=2))

    # Save mask_quality_report.json & .md
    if result.quality_report:
        qrep_json_path = output_dir / "mask_quality_report.json"
        with open(qrep_json_path, "w", encoding="utf-8") as f:
            f.write(result.quality_report.model_dump_json(indent=2))

        qrep_md_path = output_dir / "mask_quality_report.md"
        with open(qrep_md_path, "w", encoding="utf-8") as f:
            qr = result.quality_report
            md = f"# Mask Quality Audit Report\n\n"
            md += f"- **Target Object**: {args.query or input_path.stem}\n"
            md += f"- **Quality Rating**: `{qr.quality_rating.value}`\n"
            md += f"- **Foreground Pixels**: {qr.foreground_pixel_count:,} ({qr.foreground_ratio*100:.2f}% of frame)\n"
            md += f"- **Boundary Complexity**: {qr.boundary_complexity_score:.2f}\n"
            md += f"- **Connected Components**: {qr.connected_components_count}\n"
            md += f"- **Holes Count**: {qr.holes_count}\n"
            md += f"- **Thin Structures Preserved**: {qr.thin_structures_preserved}\n"
            if qr.ground_truth_iou is not None:
                md += f"- **Ground-Truth Measured IoU**: `{qr.ground_truth_iou:.4f}`\n"
                md += f"- **Dice Coefficient**: `{qr.dice_coefficient:.4f}`\n"
                md += f"- **Boundary F-Score**: `{qr.boundary_f_score:.4f}`\n"
            if qr.predicted_iou is not None:
                md += f"- **Model Internal Predicted IoU**: `{qr.predicted_iou:.4f}`\n"
            if qr.warnings:
                md += f"\n### Warnings\n"
                for w_item in qr.warnings:
                    md += f"- {w_item}\n"
            f.write(md)

    # Save segmentation_suitability_report.json & .md
    if result.suitability_report:
        srep_json_path = output_dir / "segmentation_suitability_report.json"
        with open(srep_json_path, "w", encoding="utf-8") as f:
            f.write(result.suitability_report.model_dump_json(indent=2))

        srep_md_path = output_dir / "segmentation_suitability_report.md"
        with open(srep_md_path, "w", encoding="utf-8") as f:
            sr = result.suitability_report
            md_s = f"# Segmentation Suitability Report\n\n"
            md_s += f"- **Status**: `{sr.segmentation_status.value}`\n"
            md_s += f"- **Recommended Downstream Action**: `{sr.recommended_downstream_action.value}`\n"
            md_s += f"- **Engine**: `{sr.segmentation_engine}`\n"
            md_s += f"- **Model Quality Score**: `{sr.model_quality_score}`\n"
            md_s += f"- **Potential Background Leakage**: `{sr.potential_background_leakage}`\n"
            md_s += f"- **Boundary Uncertainty**: `{sr.boundary_uncertainty_score}`\n\n"
            if sr.actionable_user_recommendations:
                md_s += "### Actionable Recommendations\n"
                for rec in sr.actionable_user_recommendations:
                    md_s += f"- {rec}\n"
            if sr.technical_notes:
                md_s += "\n### Technical Notes\n"
                for note in sr.technical_notes:
                    md_s += f"- {note}\n"
            f.write(md_s)

    # Multi-model comparative evaluation
    if getattr(args, "compare_models", False):
        logger.info("Executing comparative model evaluation (FastSAM-s vs SAM 2.1-t vs GrabCut)...")
        models_to_test = ["fastsam-s", "sam2.1-t", "grabcut_classic"]
        comp_dir = output_dir / "model_comparison"
        comp_dir.mkdir(parents=True, exist_ok=True)
        comparison_masks = {}

        for m_name in models_to_test:
            try:
                sub_seg = SegmentationEngineFactory.create_segmenter(model_name=m_name, device=args.device)
                sub_dir = comp_dir / m_name
                sub_res = sub_seg.segment_prompt(
                    evidence=evidence,
                    prompt=prompt,
                    output_dir=sub_dir,
                    quality_profile=quality_profile,
                    ground_truth_mask_path=gt_path,
                )
                m_arr = cv2.imread(sub_res.mask_uri, cv2.IMREAD_GRAYSCALE)
                comparison_masks[m_name] = m_arr
            except Exception as e:
                logger.warning(f"Comparison run for {m_name} failed: {e}")

        # Build side-by-side composite
        if len(comparison_masks) > 0:
            vis_h, vis_w = 256, 256
            orig_small = cv2.resize(img_bgr, (vis_w, vis_h))
            panels = [orig_small]
            panel_titles = ["Original"]

            for m_name in models_to_test:
                if m_name in comparison_masks:
                    mask_small = cv2.resize(comparison_masks[m_name], (vis_w, vis_h))
                    mask_rgb = cv2.cvtColor(mask_small, cv2.COLOR_GRAY2BGR)
                    panels.append(mask_rgb)
                    panel_titles.append(m_name)

            if gt_path and gt_path.exists():
                gt_small = cv2.resize(cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE), (vis_w, vis_h))
                panels.append(cv2.cvtColor(gt_small, cv2.COLOR_GRAY2BGR))
                panel_titles.append("Ground Truth")

            composite = np.hstack(panels)
            cv2.imwrite(str(comp_dir / "comparison_strip.png"), composite)
            logger.info(f"Model comparison composite saved to: {comp_dir / 'comparison_strip.png'}")

    logger.info(f"Segmentation completed in {result.inference_duration_seconds:.3f}s. Artifacts saved to: {output_dir}")
    return result


def main():
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        res = run_segmentation(args)
        print(f"\n=======================================================")
        print(f" ObjectForge AI — Segmentation Complete")
        print(f"=======================================================")
        print(f" Evidence: {args.input}")
        print(f" Output Dir: {args.output}")
        print(f" Model Used: {res.model_name} ({res.model_version}) on {res.device_used}")
        print(f" Duration: {res.inference_duration_seconds:.3f}s")
        print(f" Status: {res.status.value if res.status else 'SUCCESS'}")
        if res.suitability_report:
            print(f" Downstream Action: {res.suitability_report.recommended_downstream_action.value}")
        print(f" Candidates Generated: {len(res.candidates)}")
        print(f" Active Mask: {res.mask_uri}")
        if res.quality_report:
            print(f" Quality Rating: {res.quality_report.quality_rating.value}")
            if res.quality_report.ground_truth_iou is not None:
                print(f" Measured GT IoU: {res.quality_report.ground_truth_iou:.4f}")
            print(f" Predicted IoU: {res.quality_report.predicted_iou}")
        print(f" Foreground Cutout: {res.foreground_extraction.rgba_png_uri if res.foreground_extraction else 'N/A'}")
        print(f" Revisions in Audit Stack: {len(res.revisions)}")
        print(f"=======================================================\n")
        print(f" Foreground Cutout: {res.foreground_extraction.rgba_png_uri if res.foreground_extraction else 'N/A'}")
        print(f" Revisions in Audit Stack: {len(res.revisions)}")
        print(f"=======================================================\n")
    except Exception as e:
        logger.error(f"Segmentation failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
