"""
scripts/reconstruct_dense.py

Production CLI Tool for ObjectForge AI — Phase 01C.6:
Dense 3D Reconstruction and Mesh Generation.

Converts registered multi-view photographs into genuine dense geometry and portable 3D meshes:
- Structure-from-Motion camera pose estimation (PyCOLMAP / OpenCV SfM)
- Dense Multi-View Stereo (MVS) depth estimation via Semi-Global Block Matching
- Multi-view depth map fusion and statistical outlier removal
- Local PCA surface normal estimation with consistent camera orientation
- Screened Poisson Surface Reconstruction (with Delaunay fallback)
- Conservative manifold cleanup, normal repair, and quadric decimation
- Multi-format asset export: PLY, OBJ, and binary glTF (GLB)
- Headless Blender 4.2 LTS import verification and preview rendering
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.dense.dense_reconstructor import DenseReconstructor


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Dense 3D Reconstruction & Mesh Generation (Phase 01C.6)"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to directory containing multi-view object photographs."
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Directory to export dense point clouds, meshes (PLY, OBJ, GLB), and metrics."
    )
    parser.add_argument(
        "--masks", "-m",
        default=None,
        help="Optional path to directory containing corresponding binary foreground masks."
    )
    parser.add_argument(
        "--engine", "-e",
        choices=["auto", "pycolmap", "opencv_sfm"],
        default="auto",
        help="SfM engine implementation to execute (default: auto)."
    )
    parser.add_argument(
        "--mesher",
        choices=["auto", "poisson", "delaunay_alpha"],
        default="auto",
        help="Surface meshing method (default: auto)."
    )
    parser.add_argument(
        "--poisson-depth",
        type=int,
        default=8,
        help="Octree depth for Screened Poisson reconstruction (default: 8)."
    )
    parser.add_argument(
        "--target-faces",
        type=int,
        default=20000,
        help="Target polygon face count for simplification (default: 20000)."
    )
    parser.add_argument(
        "--device", "-d",
        choices=["cpu", "cuda"],
        default="cpu",
        help="Compute device (default: cpu)."
    )
    parser.add_argument(
        "--no-blender",
        action="store_true",
        help="Skip headless Blender 4.2 LTS verification."
    )
    return parser.parse_args()


def main():
    args = parse_args()
    input_path = Path(args.input).resolve()

    if not input_path.exists() or not input_path.is_dir():
        print(f"[ERROR] Input directory does not exist or is not a directory: {input_path}", file=sys.stderr)
        sys.exit(1)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output).resolve() if args.output else Path("artifacts/phase01c6") / f"dense_recon_{timestamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    mask_dir = Path(args.masks).resolve() if args.masks else None

    print("=" * 85)
    print(" OBJECTFORGE AI — DENSE 3D RECONSTRUCTION & MESH GENERATION (Phase 01C.6)")
    print(f" Input Directory:   {input_path}")
    print(f" Output Directory:  {out_dir}")
    print(f" Masks Directory:   {mask_dir or 'None (Full Scene)'}")
    print(f" SfM Engine:        {args.engine}")
    print(f" Meshing Method:    {args.mesher}")
    print(f" Poisson Depth:     {args.poisson_depth}")
    print(f" Target Face Count: {args.target_faces:,}")
    print(f" Compute Device:    {args.device}")
    print("=" * 85)

    reconstructor = DenseReconstructor(
        sfm_engine=args.engine,
        device=args.device,
        poisson_depth=args.poisson_depth,
        target_faces=args.target_faces,
    )

    result = reconstructor.reconstruct_dense_from_directory(
        image_dir=input_path,
        output_dir=out_dir,
        mask_dir=mask_dir,
        meshing_method=args.mesher,
        verify_with_blender=(not args.no_blender),
    )

    print("\n" + "=" * 85)
    print(" RECONSTRUCTION RESULTS & METRICS SUMMARY")
    print("=" * 85)
    print(f"  - Status:                   {result.status.value.upper()}")
    print(f"  - Registered / Input Views: {result.registered_views_count} / {result.total_input_views}")
    print(f"  - Initial Sparse Points:    {result.sparse_points_count:,}")
    print(f"  - Fused Dense Points:       {result.dense_points_count:,}")
    print(f"  - Meshing Method Used:      {result.meshing_method}")

    if result.geometry_metrics:
        m = result.geometry_metrics
        print("\n[GEOMETRY & TOPOLOGY METRICS]")
        print(f"  - Vertices:                 {m.vertex_count:,}")
        print(f"  - Faces:                    {m.face_count:,}")
        print(f"  - Watertight:               {m.is_watertight}")
        print(f"  - Manifold:                 {m.is_manifold}")
        if m.surface_area is not None:
            print(f"  - Surface Area:             {m.surface_area:.4f}")
        if m.volume is not None:
            print(f"  - Volume:                   {m.volume:.4f}")
        if m.bounding_box_extents:
            print(f"  - Bounding Box (dx, dy, dz):[{m.bounding_box_extents[0]:.3f}, {m.bounding_box_extents[1]:.3f}, {m.bounding_box_extents[2]:.3f}]")

    print("\n[PERFORMANCE & RESOURCES]")
    print(f"  - Total Execution Time:     {result.execution_duration_seconds:.2f} s")
    print(f"  - Peak RAM Usage:           {result.memory_peak_mb:.1f} MB")
    print(f"  - Engine Used:              {result.engine_used}")
    print(f"  - Device:                   {result.device_used}")

    if result.error_messages:
        print("\n[!] DIAGNOSTIC ISSUES & BLOCKERS:")
        for err in result.error_messages:
            print(f"    * {err}")

    print("\n[EXPORTED 3D ASSETS]")
    if result.dense_ply_path:
        print(f"  - Dense Point Cloud:        {result.dense_ply_path}")
    if result.mesh_ply_path:
        print(f"  - Polygon Mesh (PLY):       {result.mesh_ply_path}")
    if result.mesh_obj_path:
        print(f"  - Wavefront Mesh (OBJ):     {result.mesh_obj_path}")
    if result.mesh_glb_path:
        print(f"  - Binary glTF Mesh (GLB):   {result.mesh_glb_path}")
    preview_img = out_dir / "mesh" / "preview_render.png"
    if preview_img.exists():
        print(f"  - Blender Preview Render:   {preview_img}")
    print(f"  - Summary Manifest:         {out_dir / 'dense_reconstruction_summary.json'}")
    print("=" * 85 + "\n")

    if result.status != ProcessingStatus.COMPLETED:
        print("[WARNING] Dense 3D reconstruction did not complete successfully.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
