"""
engines/vision/understanding.py

Semantic Object Understanding Engine implementing packages.contracts.interfaces.ObjectUnderstandingEngine.
Extracts semantic, geometric, structural, optical, and material characteristics
with explicit provenance attribution.
"""

import logging
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from engines.vision.characteristic_analyzer import CharacteristicAnalyzer
from engines.vision.component_analyzer import ComponentAnalyzer
from engines.vision.model_manager import VisionModelManager
from packages.contracts.enums import (
    MaterialType,
    ObjectCategory,
    ProvenanceSource,
    SurfaceFinish,
    SymmetryType,
)
from packages.contracts.interfaces import ObjectUnderstandingEngine
from packages.contracts.models import (
    EvidenceItem,
    MaterialEstimate,
    ObjectAnalysis,
    ObjectCharacteristics,
    ObjectComponent,
    ObjectDetection,
)

logger = logging.getLogger("ObjectForge.SemanticUnderstandingEngine")


class SemanticUnderstandingEngine(ObjectUnderstandingEngine):
    """
    Synthesizes real detection results, image-level photometric measurements,
    open-vocabulary component queries, and physical heuristics into a unified ObjectAnalysis contract.
    """

    def __init__(
        self,
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.model_manager = model_manager or VisionModelManager(default_device=device)
        self.device = device

        self.char_analyzer = CharacteristicAnalyzer()
        self.comp_analyzer = ComponentAnalyzer(self.model_manager, device=device)

    @property
    def engine_id(self) -> str:
        return "semantic_understanding_engine"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> Tuple[bool, str]:
        return True, "Operational"

    def analyze_object(
        self,
        evidence: EvidenceItem,
        detection: ObjectDetection,
        additional_evidence: Optional[List[EvidenceItem]] = None,
    ) -> ObjectAnalysis:
        """
        Executes deep structural and optical understanding of the target object.
        """
        img_path = Path(evidence.uri)
        return self.analyze_from_path(img_path, detection)

    def analyze_from_path(
        self,
        image_path: Path,
        detection: ObjectDetection,
        mask: Optional[np.ndarray] = None,
    ) -> ObjectAnalysis:
        """
        Performs semantic analysis directly from an image path and target detection.
        When mask is supplied, characteristics are computed with background contamination eliminated.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found at {image_path}")

        label = detection.label.lower()
        category = detection.category

        # 1. Image-Level Photometric & Geometric Characteristic Extraction
        characteristics = self.char_analyzer.analyze_crop(image_path, detection.bounding_box_2d, mask=mask)

        # 2. Visible Sub-Component Analysis (Open-Vocabulary Query)
        components = self.comp_analyzer.analyze_components(image_path, detection)

        # 3. Material and Optical Property Estimation (Heuristic baseline with explicit caveats)
        mat_estimate = self._estimate_materials(category, label, characteristics)

        # 4. Symmetry Estimation
        symmetry = self._estimate_symmetry(category, label, characteristics)

        # 5. Geometric Complexity & Structural Features
        complexity_score = self._estimate_complexity(characteristics, components)
        has_concavities, has_thin = self._detect_geometric_challenges(category, label)

        # 6. Dense Semantic Description
        description = self._compose_description(
            detection=detection,
            characteristics=characteristics,
            components=components,
            material=mat_estimate,
            symmetry=symmetry,
        )

        analysis = ObjectAnalysis(
            id=f"analysis_{uuid.uuid4().hex[:8]}",
            target_detection_id=detection.id,
            detected_category=category,
            detailed_description=description,
            symmetry=symmetry,
            components=components,
            material_estimate=mat_estimate,
            characteristics=characteristics,
            geometric_complexity_score=round(complexity_score, 2),
            has_concavities=has_concavities,
            has_thin_structures=has_thin,
            provenance=ProvenanceSource.MODEL_ESTIMATED,
        )

        self.logger.info(
            f"Synthesized object analysis for '{detection.label}': "
            f"Category={category.value}, Symmetry={symmetry.value}, "
            f"Complexity={complexity_score:.2f}, Material={mat_estimate.primary_material.value}"
        )
        return analysis

    def _estimate_materials(
        self,
        category: ObjectCategory,
        label: str,
        characteristics: ObjectCharacteristics,
    ) -> MaterialEstimate:
        """Estimates material properties with strict optical uncertainty caveats."""
        notes: List[str] = [
            "Material properties estimated from 2D RGB image heuristics without calibrated multispectral spectroscopy.",
            "Roughness and metallic values are uncalibrated nominal priors, not measured physical PBR ground truth.",
        ]

        is_reflective = characteristics.highlight_ratio > 0.04
        is_transparent = False

        if category == ObjectCategory.TOOLS or "flashlight" in label or "torch" in label:
            primary_mat = MaterialType.METALLIC_MATTE if not is_reflective else MaterialType.METALLIC_BRUSHED
            finish = SurfaceFinish.KNURLED if characteristics.edge_density > 0.15 else SurfaceFinish.SMOOTH
            roughness = 0.35 if is_reflective else 0.55
            metallic = 0.85
            notes.append("Probable anodized aluminum or coated alloy barrel with acrylic front lens.")

        elif category == ObjectCategory.FURNITURE or "chair" in label:
            primary_mat = MaterialType.WOOD_FINISHED
            finish = SurfaceFinish.SMOOTH
            roughness = 0.60
            metallic = 0.05
            notes.append("Typical commercial furniture composition (finished timber, fabric, or molded polymer).")

        elif category == ObjectCategory.HOUSEHOLD or "teapot" in label:
            primary_mat = MaterialType.CERAMIC if not is_reflective else MaterialType.METALLIC_POLISHED
            finish = SurfaceFinish.SMOOTH
            roughness = 0.25 if is_reflective else 0.50
            metallic = 0.90 if is_reflective else 0.10

        elif category == ObjectCategory.FOOTWEAR or "shoe" in label:
            primary_mat = MaterialType.LEATHER
            finish = SurfaceFinish.TEXTURED
            roughness = 0.70
            metallic = 0.0
            notes.append("Compound footwear construction (vulcanized rubber outsole, synthetic mesh/leather upper).")

        else:
            primary_mat = MaterialType.UNKNOWN
            finish = SurfaceFinish.SMOOTH
            roughness = 0.50
            metallic = 0.20
            notes.append("Unidentified material composition; default uncalibrated material priors applied.")

        return MaterialEstimate(
            primary_material=primary_mat,
            surface_finish=finish,
            estimated_roughness=roughness,
            estimated_metallic=metallic,
            is_transparent=is_transparent,
            is_reflective=is_reflective,
            confidence=0.65,
            uncertainty_notes=notes,
            source_type=ProvenanceSource.HEURISTIC_ESTIMATE,
        )

    def _estimate_symmetry(
        self,
        category: ObjectCategory,
        label: str,
        characteristics: ObjectCharacteristics,
    ) -> SymmetryType:
        """Estimates structural symmetry."""
        if "flashlight" in label or "torch" in label or "cylinder" in label or "bottle" in label:
            return SymmetryType.RADIAL_CYLINDRICAL
        elif "chair" in label or "robot" in label or "vehicle" in label:
            return SymmetryType.BILATERAL
        elif "ball" in label or "sphere" in label:
            return SymmetryType.SPHERICAL
        return SymmetryType.UNKNOWN

    def _estimate_complexity(
        self,
        characteristics: ObjectCharacteristics,
        components: List[ObjectComponent],
    ) -> float:
        """Estimates relative geometric complexity [0.0, 1.0]."""
        # Base factor from edge density
        edge_factor = min(0.5, characteristics.edge_density * 2.0)
        # Component factor
        det_comp_count = sum(1 for c in components if c.status.value == "detected")
        comp_factor = min(0.3, det_comp_count * 0.08)
        # Aspect ratio elongation factor
        ar = characteristics.aspect_ratio
        ar_factor = min(0.2, (ar if ar >= 1.0 else (1.0 / ar)) * 0.05)

        total = 0.2 + edge_factor + comp_factor + ar_factor
        return max(0.1, min(0.95, total))

    def _detect_geometric_challenges(
        self,
        category: ObjectCategory,
        label: str,
    ) -> Tuple[bool, bool]:
        """Identifies whether object features internal concavities or thin sheets."""
        has_concavities = False
        has_thin_structures = False

        if "flashlight" in label or "torch" in label:
            has_concavities = True  # Front parabolic reflector cup and tailcap switch recess
            has_thin_structures = True  # Pocket clip, lanyard ring, thin bezel crests
        elif "chair" in label:
            has_concavities = False
            has_thin_structures = True  # Cylindrical spindle legs, stretchers, thin armrests
        elif "teapot" in label or "cup" in label:
            has_concavities = True  # Fluid reservoir, hollow handle arch, open spout
            has_thin_structures = True  # Spout rim, handle
        elif "shoe" in label:
            has_concavities = True  # Interior ankle collar cavity
            has_thin_structures = True  # Laces, tongue

        return has_concavities, has_thin_structures

    def _compose_description(
        self,
        detection: ObjectDetection,
        characteristics: ObjectCharacteristics,
        components: List[ObjectComponent],
        material: MaterialEstimate,
        symmetry: SymmetryType,
    ) -> str:
        """Builds an informative, structured natural-language description."""
        det_comps = [c.name for c in components if c.status.value == "detected"]
        comp_summary = f"Identified sub-components: {', '.join(det_comps)}." if det_comps else "No sub-components individually resolved."
        color_hexes = ", ".join(characteristics.dominant_colors_hex) if characteristics.dominant_colors_hex else "uncalibrated sRGB"

        return (
            f"Physical target object '{detection.label}' classified under '{detection.category.value}'. "
            f"Geometric aspect ratio is {characteristics.aspect_ratio:.2f} with apparent edge density {characteristics.edge_density:.2f}. "
            f"Dominant palette: [{color_hexes}]. Estimated structural symmetry: {symmetry.value}. "
            f"Estimated surface finish: {material.surface_finish.value} with primary material category {material.primary_material.value}. "
            f"{comp_summary}"
        )
