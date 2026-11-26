"""
engines/hybrid/hybrid_reconstructor.py

Master Hybrid AI Reconstruction Coordinator for ObjectForge AI Phase 01E.
Fuses evidence-based photogrammetric surface reconstructions with neural generative priors (TripoSR).
Preserves 100% of observed physical geometry, aligns coordinates via Sim(3) ICP registration,
selectively completes unobserved regions (e.g. object undersides), tags surface provenance,
and exports verified production-grade 3D assets (.glb, .obj, .blend).
"""

import os
import sys
import json
import time
import uuid
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any, Union

import cv2
import numpy as np
import trimesh

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    HybridAlignmentMetrics,
    GeometryComparisonMetrics,
    ProvenanceBreakdown,
    HybridReconstructionResult,
)
from engines.base import (
    ReconstructionConfig,
    ComputeDevice,
    InferenceProfile,
    OutputFormat,
)
from engines.triposr_adapter import TripoSREngineAdapter
from engines.dense.meshing import find_blender_binary
from engines.hybrid.spatial_aligner import SpatialAligner
from engines.hybrid.geometry_completer import GeometryCompleter
from engines.texture.textured_reconstructor import TexturedReconstructor
from engines.video.video_decoder import VideoDecoder
from engines.video.keyframe_selector import KeyframeSelector


class HybridReconstructor:
    """Coordinates hybrid fusion of photogrammetry ground truth with neural generative priors."""

    def __init__(
        self,
        device: str = "cpu",
        samples_icp: int = 600,
        icp_iterations: int = 35,
        max_compatible_error_ratio: float = 0.40,
        completion_distance_ratio: float = 0.035,
    ):
        self.device = device
        self.aligner = SpatialAligner(
            samples=samples_icp,
            icp_iterations=icp_iterations,
            max_compatible_error_ratio=max_compatible_error_ratio,
        )
        self.completer = GeometryCompleter(
            distance_threshold_ratio=completion_distance_ratio,
        )
        self.triposr_adapter = TripoSREngineAdapter()

    def reconstruct_hybrid(
        self,
        input_source: Union[str, Path, List[Union[str, Path]]],
        output_dir: Union[str, Path],
        reference_image_path: Optional[Union[str, Path]] = None,
        mesh_path: Optional[Union[str, Path]] = None,
        user_consent: bool = True,
        verify_with_blender: bool = True,
    ) -> HybridReconstructionResult:
        """
        Execute end-to-end hybrid AI reconstruction.
        
        Args:
            input_source: Photographic/video evidence or directory.
            output_dir: Destination directory for hybrid assets.
            reference_image_path: Optional primary view image for neural generative prior.
            mesh_path: Optional pre-existing photogrammetric mesh geometry.
            user_consent: Mandatory user consent parameter for approximate AI completion.
            verify_with_blender: Whether to launch headless Blender for verification and rendering.
            
        Returns:
            HybridReconstructionResult domain contract.
        """
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        job_id = f"hyb_{uuid.uuid4().hex[:8]}"

        def get_mem_mb() -> float:
            if psutil is not None:
                try:
                    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
                except Exception:
                    pass
            return 0.0

        t0 = time.perf_counter()
        error_messages: List[str] = []
        actionable_guidance: List[str] = []

        # 1. Step 1: User Consent Verification (Persistent Protocol Rule)
        if not user_consent:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = "User consent required for approximate AI geometry completion."
            error_messages.append(err)
            actionable_guidance.append("Provide explicit user consent via --consent-approximate-completion to approve neural generative completion.")
            failed_res = HybridReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                user_consent_granted=False,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
                actionable_guidance=actionable_guidance,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 2. Step 2: Ingest Photogrammetric Mesh Geometry & Reference Photograph
        print(f"\n[Hybrid Pipeline] Step 1: Ingesting photogrammetric geometry and reference view...")
        photo_mesh = None
        ref_img_path = None

        if mesh_path and Path(mesh_path).exists():
            print(f"  -> Loading existing photogrammetric mesh: {mesh_path}")
            loaded = trimesh.load(str(mesh_path))
            if isinstance(loaded, trimesh.Scene):
                photo_mesh = trimesh.util.concatenate([g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)])
            elif isinstance(loaded, trimesh.Trimesh):
                photo_mesh = loaded

        # Resolve reference image
        if reference_image_path and Path(reference_image_path).exists():
            ref_img_path = Path(reference_image_path).resolve()
        else:
            # Discover first valid image in input_source
            in_p = Path(input_source).resolve() if not isinstance(input_source, list) else Path(input_source[0]).resolve()
            if in_p.is_file():
                if in_p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                    ref_img_path = in_p
                elif in_p.suffix.lower() in [".mp4", ".mov", ".avi"]:
                    # Extract reference keyframe from video
                    decoder = VideoDecoder()
                    selector = KeyframeSelector()
                    kfs_dir = out_p / "temp_ref_kfs"
                    kfs, _ = selector.select_keyframes_from_video(in_p, kfs_dir)
                    if kfs:
                        ref_img_path = Path(kfs[0].filepath)
            elif in_p.is_dir():
                cand_imgs = sorted([p for p in in_p.rglob("*.*") if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]])
                if cand_imgs:
                    ref_img_path = cand_imgs[0]

        if photo_mesh is None:
            # Need to run photogrammetric reconstruction from input_source
            print("  -> Executing photogrammetric baseline reconstruction...")
            tex_recon = TexturedReconstructor(device=self.device)
            tex_res = tex_recon.reconstruct_textured_from_directory(
                image_dir=input_source if Path(input_source).is_dir() else Path(input_source).parent,
                output_dir=out_p / "photogrammetry",
                verify_with_blender=False,
            )
            if tex_res.status != ProcessingStatus.COMPLETED or not tex_res.mesh_glb_path:
                duration = time.perf_counter() - t0
                peak_mem = get_mem_mb()
                err = "Base photogrammetry failed to produce surface geometry for hybrid fusion."
                error_messages.append(err)
                failed_res = HybridReconstructionResult(
                    id=job_id,
                    status=ProcessingStatus.FAILED,
                    user_consent_granted=True,
                    execution_duration_seconds=round(duration, 2),
                    memory_peak_mb=peak_mem,
                    error_messages=error_messages,
                )
                self._save_summary_manifest(failed_res, out_p)
                return failed_res
            loaded = trimesh.load(str(tex_res.mesh_glb_path))
            photo_mesh = trimesh.util.concatenate([g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)]) if isinstance(loaded, trimesh.Scene) else loaded

        if ref_img_path is None or not ref_img_path.exists():
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = "Unable to locate a valid reference photograph to drive neural generative prior."
            error_messages.append(err)
            failed_res = HybridReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                user_consent_granted=True,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 3. Step 2: Generate Neural Generative Prior via TripoSR
        print(f"\n[Hybrid Pipeline] Step 2: Generating neural generative prior from {ref_img_path.name}...")
        triposr_out = out_p / "triposr_prior"
        triposr_cfg = ReconstructionConfig(
            device=ComputeDevice.CPU,
            profile=InferenceProfile.BALANCED,
            output_formats=[OutputFormat.GLB, OutputFormat.OBJ],
        )

        prior_res = self.triposr_adapter.reconstruct(
            input_path=ref_img_path,
            output_dir=triposr_out,
            config=triposr_cfg,
        )

        prior_mesh_path = prior_res.primary_mesh_path
        if not prior_mesh_path or not Path(prior_mesh_path).exists():
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = "Neural generative prior inference failed to yield valid 3D geometry."
            error_messages.append(err)
            failed_res = HybridReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                user_consent_granted=True,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        loaded_prior = trimesh.load(str(prior_mesh_path))
        prior_mesh = trimesh.util.concatenate([g for g in loaded_prior.geometry.values() if isinstance(g, trimesh.Trimesh)]) if isinstance(loaded_prior, trimesh.Scene) else loaded_prior

        # 4. Step 3: Spatial Registration & Compatibility Auditing
        print(f"\n[Hybrid Pipeline] Step 3: Registering generative prior to metric photogrammetry...")
        aligned_prior, align_metrics = self.aligner.align(
            prior_mesh=prior_mesh,
            target_mesh=photo_mesh,
        )
        print(f"  -> Alignment residual RMSE: {align_metrics.icp_residual_error:.4f} (Scale: {align_metrics.scale_factor:.2f})")

        if not align_metrics.is_compatible:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = f"Generative prior rejected due to incompatibility: {align_metrics.compatibility_rejection_reason}"
            error_messages.append(err)
            actionable_guidance.append("Observed geometry was preserved. Generative prediction differed too significantly from physical evidence.")
            failed_res = HybridReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                user_consent_granted=True,
                alignment_metrics=align_metrics,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
                actionable_guidance=actionable_guidance,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 5. Step 4: Selective Geometry Completion & Provenance Attribution
        print(f"\n[Hybrid Pipeline] Step 4: Selectively completing missing regions and tagging provenance...")
        hybrid_mesh, comp_metrics, prov_breakdown = self.completer.complete(
            photo_mesh=photo_mesh,
            aligned_prior_mesh=aligned_prior,
        )

        print(f"  -> Geometry: {comp_metrics.before_face_count:,} faces -> {comp_metrics.after_face_count:,} faces (+{comp_metrics.surface_area_increase_pct:.1f}% area)")
        print(f"  -> Provenance: {prov_breakdown.percentage_evidence_observed:.1f}% Observed, {prov_breakdown.percentage_surface_interpolated:.1f}% Interpolated, {prov_breakdown.percentage_ai_estimated:.1f}% AI Estimated")
        print(f"  -> Physical fidelity verification: Chamfer error on observed surface = {comp_metrics.observed_surface_chamfer_error:.6f}")

        if prov_breakdown.percentage_ai_estimated > 70.0:
            warn = (
                f"Excessive AI completion detected: {prov_breakdown.percentage_ai_estimated:.1f}% "
                "of object surface is AI-estimated. Reconstructed from sparse/limited visual evidence."
            )
            print(f"  [WARNING] {warn}")
            actionable_guidance.append(warn)

        # 6. Step 5: Asset Serialization (GLB, OBJ, MTL)
        print(f"\n[Hybrid Pipeline] Step 5: Exporting hybrid 3D assets...")
        hybrid_assets_dir = out_p / "hybrid_mesh"
        hybrid_assets_dir.mkdir(parents=True, exist_ok=True)

        glb_path = hybrid_assets_dir / "mesh_hybrid.glb"
        obj_path = hybrid_assets_dir / "mesh_hybrid.obj"

        hybrid_mesh.export(str(glb_path))
        hybrid_mesh.export(str(obj_path))

        # 7. Step 6: Headless Blender Validation & Provenance Viewport Rendering
        blend_path = None
        preview_render_path = None
        provenance_render_path = None

        if verify_with_blender:
            print(f"\n[Hybrid Pipeline] Step 6: Validating in Blender 4.2 LTS and rendering provenance maps...")
            blend_path, preview_render_path, provenance_render_path = self._render_blender_assets(
                glb_path=glb_path,
                output_dir=hybrid_assets_dir,
            )

        duration = time.perf_counter() - t0
        peak_mem = get_mem_mb()

        result = HybridReconstructionResult(
            id=job_id,
            status=ProcessingStatus.COMPLETED,
            generative_prior_engine="triposr_v1",
            user_consent_granted=True,
            alignment_metrics=align_metrics,
            comparison_metrics=comp_metrics,
            provenance=prov_breakdown,
            mesh_glb_path=str(glb_path),
            mesh_obj_path=str(obj_path),
            blend_path=str(blend_path) if blend_path else None,
            provenance_render_path=str(provenance_render_path) if provenance_render_path else None,
            preview_render_path=str(preview_render_path) if preview_render_path else None,
            execution_duration_seconds=round(duration, 2),
            memory_peak_mb=peak_mem,
            error_messages=[],
            actionable_guidance=[],
        )

        self._save_summary_manifest(result, out_p)
        return result

    def _render_blender_assets(
        self,
        glb_path: Path,
        output_dir: Path,
    ) -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
        """Launch headless Blender to create native .blend scene and render shaded & provenance views."""
        blender_bin = find_blender_binary()
        if not blender_bin:
            return None, None, None

        blend_out = (output_dir / "mesh_hybrid.blend").resolve()
        preview_out = (output_dir / "preview_render.png").resolve()
        prov_out = (output_dir / "provenance_render.png").resolve()

        blender_script = f"""
import bpy
import math

bpy.ops.wm.read_factory_settings(use_empty=True)

# Import GLB
bpy.ops.import_scene.gltf(filepath=r"{glb_path.resolve().as_posix()}")

# Add Camera and Light
bpy.ops.object.camera_add(location=(1.8, -2.2, 1.4), rotation=(math.radians(55), 0, math.radians(40)))
cam = bpy.context.active_object
bpy.context.scene.camera = cam

bpy.ops.object.light_add(type='SUN', location=(3, -3, 5))
sun = bpy.context.active_object
sun.data.energy = 3.5

bpy.context.scene.render.resolution_x = 960
bpy.context.scene.render.resolution_y = 720
bpy.context.scene.render.image_settings.file_format = 'PNG'

# Render Shaded Preview
bpy.context.scene.render.filepath = r"{preview_out.as_posix()}"
bpy.ops.render.render(write_still=True)

# Render Provenance Viewport (Vertex Colors)
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        mat = bpy.data.materials.new(name="ProvMat")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        vcol = nodes.new(type="ShaderNodeVertexColor")
        if bsdf and vcol:
            links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
            obj.data.materials.clear()
            obj.data.materials.append(mat)

bpy.context.scene.render.filepath = r"{prov_out.as_posix()}"
bpy.ops.render.render(write_still=True)

# Save .blend scene
bpy.ops.wm.save_as_mainfile(filepath=r"{blend_out.as_posix()}")
"""
        try:
            cmd = [blender_bin, "--background", "--python-expr", blender_script]
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            if proc.returncode == 0:
                print("  [Blender] Successfully validated hybrid scene and rendered provenance maps.")
                return blend_out, preview_out, prov_out
        except Exception as e:
            print(f"  [Notice] Blender headless execution note: {e}")

        return None, None, None

    def _save_summary_manifest(self, result: HybridReconstructionResult, out_dir: Path) -> Path:
        """Write structured summary manifest adhering to domain contracts."""
        manifest_p = out_dir / "hybrid_reconstruction_summary.json"
        with open(manifest_p, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))
        return manifest_p
