"""
scripts/render_views.py

Headless Multi-Angle 3D Mesh Renderer for ObjectForge AI.
Renders solid-shaded, wireframe, and vertex-colored views from canonical viewpoints:
Front, Rear, Left, Right, Top, and Three-Quarter (Isometric) Perspective.
Generates multi-view contact sheets and side-by-side quality assessment figures.
"""

import sys
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")  # Headless backend
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image


VIEWPOINTS = {
    "front": (0, 0),
    "rear": (0, 180),
    "left": (0, -90),
    "right": (0, 90),
    "top": (90, -90),
    "isometric": (25, 45),
}


def render_mesh_view(
    mesh: trimesh.Trimesh,
    elev: float,
    azim: float,
    style: str = "colored",  # "solid", "wireframe", "colored"
    resolution: int = 512,
    light_dir: np.ndarray = np.array([0.5, 0.5, 1.0])
) -> Image.Image:
    """
    Renders a single viewpoint of a mesh using matplotlib headless 3D engine.
    """
    fig = plt.figure(figsize=(resolution / 100.0, resolution / 100.0), dpi=100)
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("#1e1e24")
    fig.patch.set_facecolor("#1e1e24")

    # Center and normalize mesh coordinates for rendering
    v = mesh.vertices - mesh.centroid
    scale = np.max(np.abs(v))
    if scale > 0:
        v = v / scale

    faces = mesh.faces
    # Subsample faces if dense to ensure crisp, fast rendering
    max_render_faces = 15000
    if len(faces) > max_render_faces:
        step = int(np.ceil(len(faces) / max_render_faces))
        faces = faces[::step]

    triangles = v[faces]

    # Calculate lighting
    norm = light_dir / np.linalg.norm(light_dir)
    fn = mesh.face_normals[:len(faces)] if len(mesh.face_normals) >= len(faces) else np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    fn_norm = np.linalg.norm(fn, axis=1, keepdims=True)
    fn_norm[fn_norm == 0] = 1.0
    fn = fn / fn_norm
    intensity = np.clip(np.dot(fn, norm), 0.15, 1.0)

    has_vc = mesh.visual.defined and len(mesh.visual.vertex_colors) == len(mesh.vertices)

    if style == "colored" and has_vc:
        vc = mesh.visual.vertex_colors[:, :3] / 255.0
        face_colors = np.mean(vc[faces], axis=1) * intensity[:, None]
        face_colors = np.clip(face_colors, 0.0, 1.0)
        edge_color = "none"
        alpha = 1.0
    elif style == "wireframe":
        face_colors = np.tile([0.15, 0.20, 0.28, 0.4], (len(faces), 1))
        edge_color = "#4cc9f0"
        alpha = 0.8
    else:  # solid
        base_color = np.array([0.75, 0.78, 0.82])
        face_colors = base_color * intensity[:, None]
        edge_color = "none"
        alpha = 1.0

    poly = Poly3DCollection(
        triangles,
        facecolors=face_colors,
        edgecolors=edge_color,
        linewidths=0.3 if style == "wireframe" else 0.0,
        alpha=alpha
    )
    ax.add_collection3d(poly)

    # Set bounds
    bound = 1.1
    ax.set_xlim(-bound, bound)
    ax.set_ylim(-bound, bound)
    ax.set_zlim(-bound, bound)
    ax.view_init(elev=elev, azim=azim)
    ax.axis("off")

    plt.tight_layout(pad=0)
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba())
    img = Image.fromarray(rgba).convert("RGB")
    plt.close(fig)

    return img


def render_all_viewpoints(
    mesh_path: Path,
    output_dir: Path,
    prefix: str = "render"
) -> Dict[str, Path]:
    """
    Renders 6 canonical views (front, rear, left, right, top, isometric) in solid,
    wireframe, and vertex-colored styles, plus a 6-view composite contact sheet.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.load(str(mesh_path), force="mesh")
    rendered_files = {}

    # Render canonical viewpoints
    view_images = {}
    for name, (elev, azim) in VIEWPOINTS.items():
        img_colored = render_mesh_view(mesh, elev=elev, azim=azim, style="colored")
        out_path = output_dir / f"{prefix}_{name}_colored.png"
        img_colored.save(out_path)
        rendered_files[f"{name}_colored"] = out_path
        view_images[name] = img_colored

        # Also render solid and wireframe for isometric
        if name == "isometric":
            img_solid = render_mesh_view(mesh, elev=elev, azim=azim, style="solid")
            out_solid = output_dir / f"{prefix}_isometric_solid.png"
            img_solid.save(out_solid)
            rendered_files["isometric_solid"] = out_solid

            img_wire = render_mesh_view(mesh, elev=elev, azim=azim, style="wireframe")
            out_wire = output_dir / f"{prefix}_isometric_wireframe.png"
            img_wire.save(out_wire)
            rendered_files["isometric_wireframe"] = out_wire

    # Create 2x3 composite turntable contact sheet
    w, h = 512, 512
    sheet = Image.new("RGB", (w * 3, h * 2), color="#1e1e24")
    grid_order = ["front", "rear", "left", "right", "top", "isometric"]
    for idx, name in enumerate(grid_order):
        row = idx // 3
        col = idx % 3
        sheet.paste(view_images[name], (col * w, row * h))

    sheet_path = output_dir / f"{prefix}_turntable_grid.png"
    sheet.save(sheet_path)
    rendered_files["turntable_grid"] = sheet_path

    return rendered_files


def create_comparison_sheet(
    original_img_path: Path,
    preprocessed_img_path: Optional[Path],
    mesh_path: Path,
    output_path: Path,
    title: str = "ObjectForge AI Quality Evaluation"
) -> Path:
    """
    Creates a comprehensive 5-panel comparison figure:
    [Original Photo] [Preprocessed/Masked] [Solid Mesh] [Wireframe] [Colored Mesh]
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.load(str(mesh_path), force="mesh")

    # Render 3 styles from 3/4 perspective
    img_solid = render_mesh_view(mesh, elev=25, azim=45, style="solid", resolution=400)
    img_wire = render_mesh_view(mesh, elev=25, azim=45, style="wireframe", resolution=400)
    img_colored = render_mesh_view(mesh, elev=25, azim=45, style="colored", resolution=400)

    # Load input photos
    orig_img = Image.open(original_img_path).convert("RGB").resize((400, 400), Image.Resampling.LANCZOS)
    if preprocessed_img_path and preprocessed_img_path.exists():
        prep_img = Image.open(preprocessed_img_path).convert("RGB").resize((400, 400), Image.Resampling.LANCZOS)
    else:
        prep_img = orig_img

    fig, axes = plt.subplots(1, 5, figsize=(20, 4.5), dpi=120)
    fig.patch.set_facecolor("#141419")

    panels = [
        (orig_img, "Original Photograph"),
        (prep_img, "Segmented Foreground"),
        (img_solid, "Reconstructed Solid Mesh"),
        (img_wire, "Wireframe Geometry"),
        (img_colored, "Vertex-Colored Model"),
    ]

    for ax, (im, name) in zip(axes, panels):
        ax.imshow(im)
        ax.set_title(name, color="#e0e0e6", fontsize=11, fontweight="bold", pad=8)
        ax.axis("off")

    fig.suptitle(title, color="#ffffff", fontsize=14, fontweight="bold", y=0.98)
    plt.tight_layout(pad=1.2)
    plt.savefig(output_path, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)

    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multi-angle mesh renderer")
    parser.add_argument("--mesh", type=Path, required=True, help="Path to GLB/OBJ")
    parser.add_argument("--output-dir", type=Path, required=True, help="Output folder")
    parser.add_argument("--prefix", type=str, default="render", help="Filename prefix")
    args = parser.parse_args()

    results = render_all_viewpoints(args.mesh, args.output_dir, args.prefix)
    print(f"Rendered {len(results)} view files to {args.output_dir}")
