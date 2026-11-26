"""
engines/evidence/guidance_engine.py

Intelligent Capture Guidance Engine for ObjectForge AI.
Generates tailored, object-aware capture directives for QUICK, STANDARD, and PROFESSIONAL profiles.
Addresses difficult materials (specular, transparent, dark), thin components, internal topological holes,
metric scale markers, video turntable capture, and orbital camera rings.
"""

from typing import List, Optional, Dict, Any, Union

from packages.contracts.interfaces import CaptureGuidanceEngine
from packages.contracts.enums import (
    CaptureQualityProfile,
    ObjectCategory,
    MaterialType,
    ContractVersion,
)
from packages.contracts.models import (
    CaptureRecommendation,
    CaptureGuidanceReport,
    ObjectAnalysis,
    EvidenceCollection,
)

COVERAGE_GUIDELINE_DISCLAIMER = (
    "Recommended image counts and orbital ring patterns are operational capture guidelines "
    "and do not constitute guaranteed 3D reconstruction accuracy."
)


class IntelligentGuidanceEngine(CaptureGuidanceEngine):
    """Generates step-by-step photographic capture guidance tailored to object properties and quality profiles."""

    def __init__(self, default_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD):
        self.default_profile = default_profile

    @property
    def engine_id(self) -> str:
        """Unique identifier for this engine implementation."""
        return "intelligent_guidance_engine"

    @property
    def version(self) -> str:
        """Semantic version of the engine."""
        return "1.0.0"

    def is_available(self) -> bool:
        """Check whether runtime dependencies are ready."""
        return True

    def generate_guidance_report(
        self,
        profile: Optional[CaptureQualityProfile] = None,
        target_object_label: str = "object",
        detected_category: ObjectCategory = ObjectCategory.UNKNOWN,
        material_type: Optional[MaterialType] = None,
        has_thin_components: bool = False,
        has_internal_cavities: bool = False,
        aspect_ratio: float = 1.0,
    ) -> CaptureGuidanceReport:
        """Generate full CaptureGuidanceReport containing profile metrics, advice, and sequential steps."""
        prof = profile or self.default_profile

        # 1. Profile baseline parameters
        if prof == CaptureQualityProfile.QUICK:
            min_photos = 16
            max_photos = 24
            elevation_rings = 1
        elif prof == CaptureQualityProfile.PROFESSIONAL:
            min_photos = 60
            max_photos = 100
            elevation_rings = 3
        else:  # STANDARD
            min_photos = 32
            max_photos = 48
            elevation_rings = 2

        # 2. Adjust for aspect ratio or complex categories
        if aspect_ratio > 2.5 or aspect_ratio < 0.4:
            # Elongated object (e.g. flashlight, bottle, tool)
            min_photos += 4
            max_photos += 8

        # 3. Material-specific advice
        material_advice: List[str] = []
        is_metallic = (
            material_type in (MaterialType.METALLIC_POLISHED, MaterialType.METALLIC_BRUSHED, MaterialType.METALLIC_MATTE)
            or (detected_category in (ObjectCategory.TOOLS, ObjectCategory.INDUSTRIAL_PARTS))
        )
        is_transparent = (material_type in (MaterialType.GLASS_TRANSPARENT, MaterialType.GLASS_FROSTED))
        is_dark = (material_type in (MaterialType.RUBBER,))

        if is_metallic:
            material_advice.append(
                "Specular surface: Use a circular polarizing (CPL) filter, indirect diffused lighting (light tent), "
                "or sublimating 3D scanning spray (e.g. cyclododecane / AESUB) to suppress specular glare."
            )
        if is_transparent:
            material_advice.append(
                "Transparent / glass material: Pure optical triangulation cannot resolve refraction. "
                "Apply removable chalk spray or temporary matte dusting to create visible surface texture."
            )
        if is_dark:
            material_advice.append(
                "Dark / absorptive surface: Increase exposure by +1.0 to +1.5 EV, use high-CRI diffused fill lights, "
                "and ensure bright, textured contrast in background."
            )
        if not material_advice:
            material_advice.append(
                "Standard diffuse material: Maintain uniform, shadow-free illumination across all camera viewpoints."
            )

        # 4. Thin components advice
        thin_advice: List[str] = []
        if has_thin_components or detected_category in (ObjectCategory.TOOLS, ObjectCategory.ELECTRONICS):
            thin_advice.append(
                "Thin structures detected (e.g. handles, pins, lanyards): Use aperture f/8 to f/11 for deep depth-of-field. "
                "Capture dedicated close-up oblique frames perpendicular to and 45-degrees from thin edge silhouettes."
            )
        else:
            thin_advice.append("Maintain high depth of field so all foreground elements remain in sharp focus.")

        # 5. Internal cavities / apertures advice
        cavity_advice: List[str] = []
        if has_internal_cavities or detected_category in (ObjectCategory.TOOLS, ObjectCategory.INDUSTRIAL_PARTS):
            cavity_advice.append(
                "Internal topological cavities / bores: Direct oblique auxiliary fill light directly into interior recesses. "
                "Capture high-angle oblique viewpoints looking directly into internal openings."
            )
        else:
            cavity_advice.append("Ensure exterior convex boundaries have unobstructed camera line-of-sight.")

        # 6. Video capture advice
        video_advice = [
            "Video / turntable: Orbit at constant slow velocity (60-90s per complete 360-degree rotation).",
            "Camera settings: Lock auto-exposure, lock auto-focus, lock white balance, and set shutter speed >= 1/120s to eliminate motion blur.",
        ]

        # 7. Metric scale advice
        metric_scale_advice = (
            "Place a millimeter ruler, calibrated scale bar, or ArUco/AprilTag fiducial marker adjacent to the object "
            "without occluding object boundaries to ensure exact metric dimensional scaling."
        )

        # Baseline translation directive
        baseline_translation_advice = (
            "Spatial Baseline Parallax: Translate the camera physically along the orbital path (10-15 degrees or 5-10 cm between consecutive views). "
            "Do NOT stand stationary and pivot/rotate the camera, as pure rotation without baseline displacement prevents epipolar depth triangulation."
        )

        # 8. Step-by-step sequential capture recommendations
        recs: List[CaptureRecommendation] = []
        step_idx = 1

        if prof == CaptureQualityProfile.QUICK:
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Horizontal Orbital Ring (15-20 deg)",
                    instruction=f"Capture 16 to 24 evenly spaced photographs in a complete 360-degree orbit around the {target_object_label} at eye level (15-20 degree elevation).",
                    target_viewpoint="orbit_15_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Overhead Angle (45 deg)",
                    instruction=f"Capture 4 to 8 high-angle photos looking down at 45 degrees to capture top surfaces of {target_object_label}.",
                    target_viewpoint="top_45_deg",
                    is_mandatory=False,
                )
            )

        elif prof == CaptureQualityProfile.PROFESSIONAL:
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Lower Horizon Ring (10 deg)",
                    instruction=f"Capture 20 to 30 photographs in a complete 360-degree orbit at low elevation (10 degrees) to resolve base and undercut geometry.",
                    target_viewpoint="orbit_10_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Mid-Elevation Orbital Ring (35 deg)",
                    instruction=f"Capture 20 to 30 photographs in a complete 360-degree orbit at medium elevation (35 degrees) ensuring 70%+ overlap with lower ring.",
                    target_viewpoint="orbit_35_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="High-Elevation Orbital Ring (60 deg)",
                    instruction=f"Capture 20 to 30 photographs in a complete 360-degree orbit at steep elevation (60 degrees) to cover top contours.",
                    target_viewpoint="orbit_60_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Top-Down Nadir Sequence",
                    instruction=f"Capture 6 to 10 directly overhead nadir photographs covering the entire top surface of {target_object_label}.",
                    target_viewpoint="nadir_overhead",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Macro Detail & Component Close-Ups",
                    instruction=f"Capture 10 to 15 close-up macro photographs of fine details, thin sections, and internal cavities with high overlap.",
                    target_viewpoint="macro_detail",
                    is_mandatory=False,
                )
            )

        else:  # STANDARD
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Lower Horizon Ring (15 deg)",
                    instruction=f"Capture 16 to 24 photographs in a complete 360-degree orbit at 15-degree elevation around {target_object_label}.",
                    target_viewpoint="orbit_15_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Upper Elevation Ring (45 deg)",
                    instruction=f"Capture 16 to 24 photographs in a complete 360-degree orbit at 45-degree elevation ensuring 70%+ overlap with the lower ring.",
                    target_viewpoint="orbit_45_deg",
                    is_mandatory=True,
                )
            )
            step_idx += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step_idx,
                    title="Overhead Nadir Coverage",
                    instruction=f"Capture 4 to 6 overhead photographs looking directly down onto {target_object_label}.",
                    target_viewpoint="nadir_overhead",
                    is_mandatory=False,
                )
            )

        return CaptureGuidanceReport(
            profile=prof,
            target_object_label=target_object_label,
            detected_category=detected_category,
            recommended_min_photos=min_photos,
            recommended_max_photos=max_photos,
            recommended_elevation_rings=elevation_rings,
            material_advice=material_advice,
            thin_component_advice=thin_advice,
            aperture_cavity_advice=cavity_advice,
            video_capture_advice=video_advice,
            metric_scale_advice=metric_scale_advice,
            recommendations=recs,
            coverage_guideline_disclaimer=COVERAGE_GUIDELINE_DISCLAIMER,
        )

    def generate_guidance(
        self,
        analysis: ObjectAnalysis,
        current_evidence: Optional[EvidenceCollection] = None,
    ) -> List[CaptureRecommendation]:
        """Implementation of abstract CaptureGuidanceEngine interface."""
        # Derive parameters from analysis if available
        cat = analysis.category or ObjectCategory.UNKNOWN
        mat = None
        has_thin = False
        has_cavities = False

        if analysis.materials and len(analysis.materials) > 0:
            mat = analysis.materials[0].material_type

        # Check for thin parts or cavities in components
        if analysis.components:
            for comp in analysis.components:
                cname = comp.name.lower()
                if any(k in cname for k in ["loop", "strap", "pin", "wire", "handle", "bracket"]):
                    has_thin = True
                if any(k in cname for k in ["lens", "hole", "bore", "cavity", "reflector", "opening"]):
                    has_cavities = True

        rep = self.generate_guidance_report(
            profile=self.default_profile,
            target_object_label=analysis.category.value if analysis.category else "object",
            detected_category=cat,
            material_type=mat,
            has_thin_components=has_thin,
            has_internal_cavities=has_cavities,
        )
        return rep.recommendations
