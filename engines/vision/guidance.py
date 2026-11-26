"""
engines/vision/guidance.py

Object-specific capture guidance generator for ObjectForge AI.
Constructs targeted photogrammetric capture checklists based on object category,
visible sub-components, surface characteristics, and lighting conditions.
"""

import logging
from typing import List, Optional

from engines.vision.base import BaseCaptureGuidanceGenerator
from packages.contracts.enums import ObjectCategory
from packages.contracts.models import (
    CaptureRecommendation,
    ObjectAnalysis,
    ObjectCharacteristics,
    ObjectDetection,
)

logger = logging.getLogger("ObjectForge.CaptureGuidanceGenerator")


class CaptureGuidanceGenerator(BaseCaptureGuidanceGenerator):
    """
    Generates actionable, personalized capture checklists tailored to the object.
    Explicitly caveats that recommendations during Phase 01C.2 are heuristic and
    category-guided, rather than 3D camera ray coverage calculations.
    """

    def generate_guidance(
        self,
        object_analysis: ObjectAnalysis,
        target_detection: ObjectDetection,
        characteristics: Optional[ObjectCharacteristics] = None,
    ) -> List[CaptureRecommendation]:
        """
        Produces an ordered list of capture recommendations.
        """
        cat = object_analysis.detected_category
        label = target_detection.label.lower()
        recs: List[CaptureRecommendation] = []
        step = 1

        # 1. 360-degree orbital elevation ring (universal foundation)
        recs.append(
            CaptureRecommendation(
                step_number=step,
                title="Capture Eye-Level 360° Ring",
                instruction=(
                    f"Orbit completely around the {target_detection.label} at eye level, "
                    f"capturing 16 to 24 photos with approximately 70% visual overlap between adjacent frames."
                ),
                target_viewpoint="eye_level_360",
                target_component="main_body",
                is_mandatory=True,
            )
        )
        step += 1

        # 2. Elevated 45-degree oblique ring
        recs.append(
            CaptureRecommendation(
                step_number=step,
                title="Capture Elevated 45° Ring",
                instruction=(
                    f"Step up to a 45-degree high elevation angle and capture another complete 360° ring "
                    f"to register top surfaces and planar features."
                ),
                target_viewpoint="elevated_45_deg",
                target_component="top_surfaces",
                is_mandatory=True,
            )
        )
        step += 1

        # 3. Category & Component-Specific Guidance
        if cat == ObjectCategory.TOOLS or "flashlight" in label or "torch" in label:
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Front Emitter & Lens Cavity",
                    instruction=(
                        "Capture direct axial photographs facing straight into the front lens and reflector cone. "
                        "Avoid direct flash reflections to preserve internal geometric depth."
                    ),
                    target_viewpoint="axial_front",
                    target_component="lens",
                    is_mandatory=True,
                )
            )
            step += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Tailcap & Power Switch",
                    instruction=(
                        "Capture direct axial photographs of the tailcap, power button, and lanyard holes "
                        "to resolve concave switch recesses."
                    ),
                    target_viewpoint="axial_rear",
                    target_component="rear_cap",
                    is_mandatory=False,
                )
            )
            step += 1

        elif cat == ObjectCategory.FURNITURE or "chair" in label:
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Leg Junctions & Underside",
                    instruction=(
                        "Lower camera close to floor level looking upward to capture leg joints, crossbars, "
                        "and the underside of the seat cushion."
                    ),
                    target_viewpoint="low_angle_underside",
                    target_component="legs",
                    is_mandatory=True,
                )
            )
            step += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Backrest & Lumbar Contours",
                    instruction=(
                        "Capture high-detail vertical passes along the front and rear curves of the backrest."
                    ),
                    target_viewpoint="vertical_profile",
                    target_component="backrest",
                    is_mandatory=False,
                )
            )
            step += 1

        elif cat == ObjectCategory.FOOTWEAR or "shoe" in label:
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Outsole Tread Pattern",
                    instruction=(
                        "If possible, position footwear vertically or capture clear angled underside views "
                        "to resolve bottom rubber tread geometry."
                    ),
                    target_viewpoint="bottom_tread",
                    target_component="sole",
                    is_mandatory=True,
                )
            )
            step += 1
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Laces & Collar Cavity",
                    instruction=(
                        "Photograph downward into the ankle collar opening and along the eyestay laces."
                    ),
                    target_viewpoint="collar_overhead",
                    target_component="laces",
                    is_mandatory=False,
                )
            )
            step += 1

        elif cat == ObjectCategory.HOUSEHOLD or "teapot" in label:
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Spout Bore & Handle Underside",
                    instruction=(
                        "Focus on the opening aperture of the pouring spout and the hollow under the handle arch."
                    ),
                    target_viewpoint="spout_handle_closeups",
                    target_component="spout",
                    is_mandatory=True,
                )
            )
            step += 1

        else:
            # Generic unfamiliar / industrial object capture
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Capture Multi-Height Elevation Rings",
                    instruction=(
                        f"For novel objects like '{target_detection.label}', capture at least three distinct elevation heights "
                        f"(low, mid, and high) to resolve self-occluded contours and concavities."
                    ),
                    target_viewpoint="multi_elevation_rings",
                    target_component="main_body",
                    is_mandatory=True,
                )
            )
            step += 1

        # 4. Photometric / Highlight Specific Advice
        if characteristics and characteristics.highlight_ratio > 0.05:
            recs.append(
                CaptureRecommendation(
                    step_number=step,
                    title="Use Diffuse Illumination",
                    instruction=(
                        "Prominent specular highlights detected. Diffuse your light source or photograph in indirect, "
                        "shadowless lighting to prevent photogrammetry point matching errors on glossy surfaces."
                    ),
                    target_viewpoint="lighting_adjustment",
                    target_component="glossy_surfaces",
                    is_mandatory=False,
                )
            )
            step += 1

        # 5. Known Physical Scale Reference
        recs.append(
            CaptureRecommendation(
                step_number=step,
                title="Include Metric Scale Marker (Optional)",
                instruction=(
                    "If dimensional millimeter accuracy is required, place a ruler or fiducial marker beside the object. "
                    "Otherwise, reconstructed meshes will be exported in normalized uncalibrated units."
                ),
                target_viewpoint="scale_reference",
                target_component="workspace",
                is_mandatory=False,
            )
        )

        logger.info(f"Generated {len(recs)} capture recommendations for {target_detection.label}")
        return recs
