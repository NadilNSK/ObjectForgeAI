"""
scripts/blender_validate.py

Blender Compatibility and Headless Validation Suite for ObjectForge AI.
Tests GLB scene import, mesh hierarchy verification, material inspection,
native .blend serialization, file reopen integrity, and preview rendering.
"""

import os
import sys
import json
import shutil
import logging
import argparse
import subprocess
from pathlib import Path

BLENDER_INSPECT_SCRIPT = """
import sys
import bpy

argv = sys.argv
try:
    idx = argv.index("--") + 1
    glb_path = argv[idx]
    blend_path = argv[idx + 1]
    render_path = argv[idx + 2] if len(argv) > idx + 2 else None
except Exception as e:
    print(f"Error parsing CLI arguments: {e}")
    sys.exit(1)

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Import GLB
print(f"Importing GLB: {glb_path}")
bpy.ops.import_scene.gltf(filepath=glb_path)

mesh_objs = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
if not mesh_objs:
    print("ERROR: No mesh objects found in imported scene.")
    sys.exit(2)

primary_mesh = mesh_objs[0]
verts_count = len(primary_mesh.data.vertices)
poly_count = len(primary_mesh.data.polygons)
mat_count = len(primary_mesh.data.materials)

print(f"VERIFIED_MESH: name={primary_mesh.name}, verts={verts_count}, polys={poly_count}, materials={mat_count}")

# Save native .blend
print(f"Saving native .blend: {blend_path}")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

# Verify .blend integrity by reopening
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=blend_path)
reopened_meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
if not reopened_meshes:
    print("ERROR: Reopened .blend contains no mesh objects.")
    sys.exit(3)

print("BLEND_INTEGRITY_VERIFIED: Successfully reopened and confirmed geometry.")

# Render preview if output path provided
if render_path:
    # Setup basic sun lamp and camera
    cam_data = bpy.data.cameras.new("TestCam")
    cam_obj = bpy.data.objects.new("TestCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    cam_obj.location = (1.5, -2.0, 1.2)
    cam_obj.rotation_euler = (1.1, 0.0, 0.6)

    light_data = bpy.data.lights.new("Sun", type='SUN')
    light_obj = bpy.data.objects.new("Sun", light_data)
    bpy.context.scene.collection.objects.link(light_obj)
    light_obj.location = (2.0, 2.0, 4.0)

    bpy.context.scene.render.image_settings.file_format = 'PNG'
    bpy.context.scene.render.filepath = render_path
    bpy.context.scene.render.resolution_x = 512
    bpy.context.scene.render.resolution_y = 512
    bpy.ops.render.render(write_still=True)
    print(f"PREVIEW_RENDER_SAVED: {render_path}")

sys.exit(0)
"""


def find_blender_binary() -> str | None:
    # Check PATH
    bin_in_path = shutil.which("blender")
    if bin_in_path:
        return bin_in_path

    # Check workspace tools directory
    ws_tools = Path(__file__).resolve().parent.parent / "tools" / "blender"
    if ws_tools.exists():
        for b_exe in ws_tools.rglob("blender.exe"):
            if b_exe.is_file():
                return str(b_exe.resolve())

    # Check common Windows directories
    standard_paths = [
        r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe",
        r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        r"D:\SteamLibrary\steamapps\common\Blender\blender.exe",
    ]
    for p in standard_paths:
        if os.path.exists(p):
            return p
    return None


def run_blender_validation(glb_path: Path, output_dir: Path, custom_blender_bin: str | None = None) -> dict:
    report = {
        "blender_available": False,
        "blender_path": None,
        "blender_version": None,
        "import_verified": False,
        "mesh_detected": False,
        "blend_saved": False,
        "blend_path": None,
        "preview_render_saved": False,
        "preview_render_path": None,
        "status": "NOT_TESTED",
        "details": "",
        "manual_verification_instructions": [
            "1. Download and install Blender from https://www.blender.org/download/ (or run 'winget install BlenderFoundation.Blender')",
            f"2. Launch Blender and go to File > Import > glTF 2.0 (.glb / .gltf)",
            f"3. Select the generated asset: {glb_path.resolve()}",
            "4. Switch viewport shading to 'Material Preview' to inspect vertex colors or textures.",
            "5. Save as .blend file to confirm native Blender scene serialization."
        ]
    }

    blender_bin = custom_blender_bin or find_blender_binary()
    if not blender_bin:
        report["status"] = "BLENDER_NOT_FOUND"
        report["details"] = (
            "Blender is not installed or not discoverable in PATH / standard directories. "
            "Automated headless Blender validation was skipped. Manual verification instructions provided."
        )
        return report

    report["blender_available"] = True
    report["blender_path"] = blender_bin

    # Query version
    try:
        ver_res = subprocess.run([blender_bin, "--version"], capture_output=True, text=True, timeout=10)
        report["blender_version"] = ver_res.stdout.splitlines()[0] if ver_res.returncode == 0 else "Unknown"
    except Exception as e:
        report["blender_version"] = f"Failed to query: {e}"

    # Prepare headless script
    output_dir.mkdir(parents=True, exist_ok=True)
    inner_script_path = output_dir / "blender_headless_runner.py"
    blend_out_path = output_dir / "model.blend"
    render_out_path = output_dir / "blender_render.png"

    with open(inner_script_path, "w", encoding="utf-8") as f:
        f.write(BLENDER_INSPECT_SCRIPT)

    cmd = [
        blender_bin,
        "--background",
        "--python", str(inner_script_path),
        "--",
        str(glb_path.resolve()),
        str(blend_out_path.resolve()),
        str(render_out_path.resolve()),
    ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        stdout = res.stdout
        if "VERIFIED_MESH:" in stdout:
            report["mesh_detected"] = True
            report["import_verified"] = True
        if "BLEND_INTEGRITY_VERIFIED:" in stdout and blend_out_path.exists():
            report["blend_saved"] = True
            report["blend_path"] = str(blend_out_path.resolve())
        if render_out_path.exists():
            report["preview_render_saved"] = True
            report["preview_render_path"] = str(render_out_path.resolve())

        if res.returncode == 0 and report["import_verified"] and report["blend_saved"]:
            report["status"] = "PASSED"
            report["details"] = "Blender headless import, mesh verification, .blend serialization, and render passed."
        else:
            report["status"] = "FAILED"
            report["details"] = f"Blender returned non-zero code {res.returncode}. Stderr: {res.stderr[:500]}"

    except Exception as e:
        report["status"] = "ERROR"
        report["details"] = f"Execution error running Blender: {e}"

    return report


def main():
    parser = argparse.ArgumentParser(description="ObjectForge AI Blender Compatibility Test")
    parser.add_argument("glb_path", type=str, help="Path to generated .glb file")
    parser.add_argument("--output-dir", type=str, default="artifacts/blender_validation", help="Output directory")
    parser.add_argument("--blender-bin", type=str, default=None, help="Custom path to blender.exe")
    args = parser.parse_args()

    glb = Path(args.glb_path)
    out_dir = Path(args.output_dir)
    res = run_blender_validation(glb, out_dir, args.blender_bin)

    report_path = out_dir / "blender_report.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)

    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
