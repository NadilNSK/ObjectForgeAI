"""
scripts/reconstruct_video.py

Production Command Line Interface for ObjectForge AI Phase 01D:
Intelligent Video-to-3D Reconstruction and Motion Trajectory Integration.

Transforms raw video recordings into calibrated keyframes, tracks target objects,
executes photogrammetry, and exports textured PBR 3D assets (.glb, .obj, .blend).

Usage:
    python scripts/reconstruct_video.py --input path/to/video.mp4 --output artifacts/video_recon
"""

import sys
import argparse
import traceback
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import (
    CaptureQualityProfile,
    ProcessingStatus,
)
from engines.video.video_reconstructor import VideoReconstructor


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Video-to-3D Reconstruction Pipeline (Phase 01D)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        nargs="+",
        help="Path to input video file (.mp4, .mov, etc.), directory of videos/photos, or list of files.",
    )
    parser.add_argument(
        "--output", "-o",
        required=True,
        help="Destination directory for reconstructed 3D assets, keyframes, and diagnostics.",
    )
    parser.add_argument(
        "--profile",
        default="STANDARD",
        choices=["QUICK", "STANDARD", "PROFESSIONAL"],
        help="Keyframe selection density and reconstruction quality profile.",
    )
    parser.add_argument(
        "--target-prompt",
        default=None,
        help="Optional target object label to focus detection and tracking (e.g. 'dice', 'flashlight').",
    )
    parser.add_argument(
        "--mesh",
        default=None,
        help="Optional pre-existing polygonal 3D mesh geometry (.glb, .ply, .obj).",
    )
    parser.add_argument(
        "--engine",
        default="pycolmap",
        choices=["pycolmap", "cv_sfm"],
        help="Structure-from-Motion camera registration engine.",
    )
    parser.add_argument(
        "--unwrap",
        default="auto",
        choices=["auto", "blender_smart_project", "conformal_box"],
        help="UV unwrapping parameterization algorithm.",
    )
    parser.add_argument(
        "--texture-res",
        type=int,
        default=1024,
        help="Resolution of baked PBR texture atlas (e.g. 512, 1024, 2048).",
    )
    parser.add_argument(
        "--device",
        default="cpu",
        choices=["cpu", "cuda"],
        help="Compute device for vision and reconstruction.",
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

    profile_enum = CaptureQualityProfile[args.profile.upper()]

    print("================================================================================")
    print(" OBJECTFORGE AI — PHASE 01D VIDEO-TO-3D RECONSTRUCTION")
    print("================================================================================")
    print(f" Input Source:       {input_paths}")
    print(f" Output Directory:   {out_dir}")
    print(f" Quality Profile:    {profile_enum.value}")
    print(f" Target Prompt:      {args.target_prompt or 'None'}")
    print(f" SfM Engine:         {args.engine}")
    print(f" Texture Resolution: {args.texture_res}x{args.texture_res}")
    print(f" Device:             {args.device}")
    print(f" Blender Validation: {'Disabled' if args.no_blender else 'Enabled'}")
    print("================================================================================")

    try:
        reconstructor = VideoReconstructor(
            profile=profile_enum,
            sfm_engine=args.engine,
            device=args.device,
            texture_resolution=(args.texture_res, args.texture_res),
            unwrap_method=args.unwrap,
        )

        result = reconstructor.reconstruct_from_video(
            input_source=input_paths,
            output_dir=out_dir,
            target_prompt=args.target_prompt,
            mesh_path=args.mesh,
            verify_with_blender=not args.no_blender,
        )

        print("\n--------------------------------------------------------------------------------")
        print(" RECONSTRUCTION EXECUTION SUMMARY")
        print("--------------------------------------------------------------------------------")
        print(f" Status:             {result.status.value}")
        print(f" Input Videos:       {len(result.source_videos)}")
        print(f" Total Raw Frames:   {result.total_extracted_frames}")
        print(f" Selected Keyframes: {result.selected_keyframes_count}")
        print(f" Processing Time:    {result.execution_duration_seconds:.2f} s")
        print(f" Peak Memory (RSS):  {result.memory_peak_mb:.2f} MB")

        if result.status == ProcessingStatus.COMPLETED:
            print(f"\n[Artifacts Generated]")
            if result.mesh_glb_path:
                print(f"  - Textured GLB: {result.mesh_glb_path}")
            if result.mesh_obj_path:
                print(f"  - Textured OBJ: {result.mesh_obj_path}")
            if result.blend_path:
                print(f"  - Blender Scene: {result.blend_path}")
            print(f"  - Summary Manifest: {out_dir / 'video_reconstruction_summary.json'}")
            print("\n================================================================================")
            print(" SUCCESS: Video-to-3D Reconstruction Completed.")
            print("================================================================================")
            sys.exit(0)
        else:
            print(f"\n[Execution Failed / Blocked]")
            for err in result.error_messages:
                print(f"  ! Error: {err}")
            if result.actionable_guidance:
                print(f"\n[Actionable Capture Guidance]")
                for guide in result.actionable_guidance:
                    print(f"  * {guide}")
            print(f"  - Summary Manifest: {out_dir / 'video_reconstruction_summary.json'}")
            print("\n================================================================================")
            print(" FAILED: Video-to-3D Reconstruction Could Not Complete.")
            print("================================================================================")
            sys.exit(1)

    except Exception as e:
        print(f"\n[Fatal Pipeline Error] {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
