"""
scripts/analyze_evidence.py

Production CLI Tool for ObjectForge AI — Phase 01C.4:
Intelligent Evidence Quality Analyzer and Capture Guidance.

Analyzes input photographs, directory of multi-view images, or video stream for:
- Format, dimension, integrity, and corruption validation (preserving raw evidence)
- Laplacian variance sharpness, motion blur heuristic, exposure clipping, RMS contrast
- Exact SHA-256 duplicate detection and perceptual hash (dHash) near-duplicate detection
- SIFT/ORB feature matching with RANSAC Fundamental Matrix geometric verification
- Preliminary covisibility connectivity graph construction, clustering, and plot generation
- Multi-view lighting consistency audit
- Object-aware capture guidance for QUICK, STANDARD, and PROFESSIONAL profiles
- Reconstruction readiness assessment (READY, ATTEMPT_REGISTRATION, APPROXIMATE_GENERATION_ONLY)
"""

import argparse
import sys
import os
from pathlib import Path
from datetime import datetime, timezone

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from packages.contracts.enums import CaptureQualityProfile, ReadinessStatus, ReconstructionReadinessMode
from engines.evidence.engine import UnifiedEvidenceEngine


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Intelligent Evidence Quality Analyzer & Capture Guidance (Phase 01C.4)"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to an image file, directory of images, or video file to audit."
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Directory to save generated JSON reports and connectivity graph visualization."
    )
    parser.add_argument(
        "--profile", "-p",
        choices=["QUICK", "STANDARD", "PROFESSIONAL"],
        default="STANDARD",
        help="Capture quality profile to evaluate guidance against (default: STANDARD)."
    )
    parser.add_argument(
        "--target-label", "-l",
        default="object",
        help="Label or description of the target physical object."
    )
    parser.add_argument(
        "--device",
        choices=["cpu", "cuda"],
        default="cpu",
        help="Compute device for execution (default: cpu)."
    )
    parser.add_argument(
        "--video-interval",
        type=float,
        default=1.0,
        help="Frame extraction interval in seconds if input is a video file (default: 1.0s)."
    )
    return parser.parse_args()


def main():
    args = parse_args()
    input_path = Path(args.input).resolve()

    if not input_path.exists():
        print(f"[ERROR] Input path does not exist: {input_path}", file=sys.stderr)
        sys.exit(1)

    # Determine output directory
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output).resolve() if args.output else Path("artifacts/phase01c4") / f"evidence_audit_{timestamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    profile = CaptureQualityProfile[args.profile]

    print("=" * 80)
    print(" OBJECTFORGE AI — INTELLIGENT EVIDENCE QUALITY & CAPTURE GUIDANCE")
    print(f" Input:        {input_path}")
    print(f" Output Dir:   {out_dir}")
    print(f" Profile:      {profile.value}")
    print(f" Target Object: {args.target_label}")
    print(f" Device:       {args.device}")
    print("=" * 80)

    engine = UnifiedEvidenceEngine(default_profile=profile, device=args.device)

    start_time = datetime.now(timezone.utc)
    report = engine.analyze(
        input_target=input_path,
        profile=profile,
        target_object_label=args.target_label,
        output_dir=out_dir,
        video_sample_interval_sec=args.video_interval,
    )
    elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()

    # Terminal summary presentation
    print("\n[1] EVIDENCE INGESTION REPORT:")
    ing = report.ingestion
    print(f"  - Total Files Inspected: {ing.total_files_inspected}")
    print(f"  - Valid Usable Files:    {ing.valid_files_count}")
    print(f"  - Corrupted Files:       {ing.corrupted_files_count}")
    print(f"  - Rejected Limit Files:  {ing.rejected_files_count}")

    print("\n[2] QUALITY ANALYSIS SUMMARY:")
    if report.quality_reports:
        n_q = len(report.quality_reports)
        mean_sharp = sum(q.sharpness_score for q in report.quality_reports) / n_q
        mean_contrast = sum(q.contrast_score for q in report.quality_reports) / n_q
        blurry_count = sum(1 for q in report.quality_reports if q.has_motion_blur)
        clipped_count = sum(1 for q in report.quality_reports if q.has_underexposure or q.has_overexposure)
        mean_feas = sum(q.reconstruction_feasibility for q in report.quality_reports) / n_q

        print(f"  - Audited Frames Count:  {n_q}")
        print(f"  - Mean Sharpness Score:  {mean_sharp:.4f}")
        print(f"  - Mean Contrast Score:   {mean_contrast:.4f}")
        print(f"  - Blur Detected Frames:  {blurry_count}/{n_q}")
        print(f"  - Exposure Defect Frames:{clipped_count}/{n_q}")
        print(f"  - Mean Feasibility:      {mean_feas:.4f}")
    else:
        print("  - No valid frames available for quality auditing.")

    if report.multi_image:
        print("\n[3] MULTI-IMAGE & COVISIBILITY GRAPH:")
        m = report.multi_image
        print(f"  - Exact Duplicate Groups:{len(m.exact_duplicate_groups)} (Total items: {m.exact_duplicates_count})")
        print(f"  - Near-Duplicate Pairs:  {m.near_duplicates_count}")
        g = m.connectivity_graph
        print(f"  - Total Image Nodes:     {g.total_images}")
        print(f"  - Verified Edges:        {g.connected_pairs_count}")
        print(f"  - Covisibility Density:  {g.covisibility_density * 100:.2f}%")
        print(f"  - Connected Clusters:    {len(g.clusters)}")
        print(f"  - Largest Component:     {g.largest_component_size} images")
        print(f"  - Isolated Images:       {len(g.isolated_image_ids)}")
        print(f"  - Lighting Consistent:   {m.lighting_consistency.is_consistent} (Var: {m.lighting_consistency.mean_luminance_variance:.2f})")

    print("\n[4] CAPTURE GUIDANCE RECOMMENDATIONS:")
    guidance = report.guidance
    print(f"  - Recommended Photos:    {guidance.recommended_min_photos} - {guidance.recommended_max_photos}")
    print(f"  - Elevation Rings:       {guidance.recommended_elevation_rings}")
    print(f"  - Metric Scale Advice:   {guidance.metric_scale_advice}")
    if guidance.material_advice:
        print(f"  - Material Directive:    {guidance.material_advice[0]}")
    if guidance.thin_component_advice:
        print(f"  - Thin Features:         {guidance.thin_component_advice[0]}")
    if guidance.aperture_cavity_advice:
        print(f"  - Cavities & Holes:      {guidance.aperture_cavity_advice[0]}")
    print(f"  - Disclaimer:            {guidance.coverage_guideline_disclaimer}")

    print("\n[5] RECONSTRUCTION READINESS ASSESSMENT:")
    readiness = report.readiness
    status_str = readiness.readiness_status.value
    mode_str = readiness.recommended_mode.value
    print(f"  - Readiness Status:      {status_str}")
    print(f"  - Recommended Mode:      {mode_str}")
    print(f"  - Single-View Feasible:  {readiness.is_single_view_feasible}")
    print(f"  - Photogrammetry Feasible: {readiness.is_photogrammetry_feasible}")
    print(f"  - Hybrid Feasible:       {readiness.is_hybrid_feasible}")
    print(f"  - Est. Registration Rate: {readiness.estimated_photogrammetry_registration_rate * 100:.1f}%")

    if readiness.readiness_reasons:
        print("  - Diagnostic Reasons:")
        for r in readiness.readiness_reasons:
            print(f"    * {r}")

    if readiness.blockers:
        print("  - Hard Blockers:")
        for b in readiness.blockers:
            print(f"    ! {b}")

    if readiness.actionable_user_steps:
        print("  - Actionable User Steps:")
        for s in readiness.actionable_user_steps:
            print(f"    > {s}")

    print("\n" + "=" * 80)
    print(f" Analysis completed in {elapsed:.2f} seconds.")
    print(f" Structured reports saved to: {out_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
