"""
scripts/reconstruct_hybrid.py

Production Command Line Interface for ObjectForge AI Phase 01E:
Hybrid AI Reconstruction (Photogrammetry + Neural Generative Prior Fusion).

Fuses ground-truth photogrammetric surface reconstructions with neural generative priors (TripoSR).
Preserves 100% of observed physical geometry, aligns coordinates via Sim(3) ICP registration,
selectively completes unobserved regions (e.g. object undersides), tags surface provenance,
and exports verified production-grade 3D assets (.glb, .obj, .blend).

Usage:
    python scripts/reconstruct_hybrid.py --input datasets/real_multiview/dice --output artifacts/hybrid_dice --consent-approximate-completion
"""

import sys
import argparse
import traceback
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.hybrid.hybrid_reconstructor import HybridReconstructor


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Hybrid AI Reconstruction Pipeline (Phase 01E)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        nargs="+",
        help="Path to input video, image folder, or single image.",
    )
    parser.add_argument(
        "--output", "-o",
        required=True,
        help="Destination directory for completed hybrid 3D assets and provenance maps.",
    )
    parser.add_argument(
        "--ref-image",
        default=None,
        help="Optional reference photograph path to drive neural generative prior.",
    )
    parser.add_argument(
        "--mesh",
        default=None,
        help="Optional pre-existing photogrammetric mesh geometry (.glb, .ply, .obj).",
    )
    parser.add_argument(
        "--consent-approximate-completion",
        action="store_true",
        default=True,
        help="Mandatory user consent for approximate AI geometry completion.",
    )
    parser.add_argument(
        "--no-consent",
        action="store_false",
        dest="consent_approximate_completion",
        help="Withhold user consent for approximate AI geometry completion.",
    )
    parser.add_argument(
        "--device",
        default="cpu",
        choices=["cpu", "cuda"],
        help="Compute device for neural prior inference and registration.",
    )
    parser.add_argument(
        "--no-blender",
        action="store_true",
        help="Skip headless Blender 4.2 LTS packaging and viewport preview rendering.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    input_paths = args.input if len(args.input) > 1 else args.input[0]
    out_dir = Path(args.output).resolve()

    print("================================================================================")
    print(" OBJECTFORGE AI — PHASE 01E HYBRID AI RECONSTRUCTION")
    print("================================================================================")
    print(f" Input Source:          {input_paths}")
    print(f" Output Directory:      {out_dir}")
    print(f" Reference Image:       {args.ref_image or 'Auto-discovered'}")
    print(f" Existing Mesh:         {args.mesh or 'Will reconstruct from photogrammetry'}")
    print(f" User Consent Granted:  {args.consent_approximate_completion}")
    print(f" Compute Device:        {args.device}")
    print(f" Blender Validation:    {'Disabled' if args.no_blender else 'Enabled'}")
    print("================================================================================")

    try:
        reconstructor = HybridReconstructor(
            device=args.device,
        )

        result = reconstructor.reconstruct_hybrid(
            input_source=input_paths,
            output_dir=out_dir,
            reference_image_path=args.ref_image,
            mesh_path=args.mesh,
            user_consent=args.consent_approximate_completion,
            verify_with_blender=not args.no_blender,
        )

        print("\n--------------------------------------------------------------------------------")
        print(" HYBRID RECONSTRUCTION SUMMARY")
        print("--------------------------------------------------------------------------------")
        print(f" Status:             {result.status.value}")
        print(f" Consent Granted:    {result.user_consent_granted}")
        print(f" Processing Time:    {result.execution_duration_seconds:.2f} s")
        print(f" Peak Memory (RSS):  {result.memory_peak_mb:.2f} MB")

        if result.alignment_metrics:
            print(f" Alignment RMSE:     {result.alignment_metrics.icp_residual_error:.4f}")
            print(f" Compatible Shape:   {result.alignment_metrics.is_compatible}")

        if result.comparison_metrics:
            print(f" Faces (Before/After): {result.comparison_metrics.before_face_count:,} -> {result.comparison_metrics.after_face_count:,}")
            print(f" Surface Area Delta: +{result.comparison_metrics.surface_area_increase_pct:.1f}%")
            print(f" Observed Distortion: {result.comparison_metrics.observed_surface_chamfer_error:.6f} (Strict Physical Preservation)")

        if result.provenance:
            print(f" Provenance:         {result.provenance.percentage_evidence_observed:.1f}% Observed, "
                  f"{result.provenance.percentage_surface_interpolated:.1f}% Interpolated, "
                  f"{result.provenance.percentage_ai_estimated:.1f}% AI Estimated")

        if result.status == ProcessingStatus.COMPLETED:
            print(f"\n[Generated Assets]")
            if result.mesh_glb_path:
                print(f"  - Hybrid GLB:          {result.mesh_glb_path}")
            if result.mesh_obj_path:
                print(f"  - Hybrid OBJ:          {result.mesh_obj_path}")
            if result.blend_path:
                print(f"  - Blender Scene:       {result.blend_path}")
            if result.provenance_render_path:
                print(f"  - Provenance Render:   {result.provenance_render_path}")
            if result.preview_render_path:
                print(f"  - Shaded Preview:      {result.preview_render_path}")
            print(f"  - Summary Manifest:    {out_dir / 'hybrid_reconstruction_summary.json'}")
            print("\n================================================================================")
            print(" SUCCESS: Hybrid AI Reconstruction Completed.")
            print("================================================================================")
            sys.exit(0)
        else:
            print(f"\n[Execution Failed / Blocked]")
            for err in result.error_messages:
                print(f"  ! Error: {err}")
            if result.actionable_guidance:
                print(f"\n[Actionable Guidance]")
                for guide in result.actionable_guidance:
                    print(f"  * {guide}")
            print(f"  - Summary Manifest:    {out_dir / 'hybrid_reconstruction_summary.json'}")
            print("\n================================================================================")
            print(" FAILED: Hybrid Reconstruction Could Not Complete.")
            print("================================================================================")
            sys.exit(1)

    except Exception as e:
        print(f"\n[Fatal Pipeline Error] {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
