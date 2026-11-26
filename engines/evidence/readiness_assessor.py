"""
engines/evidence/readiness_assessor.py

Reconstruction Readiness Assessor for ObjectForge AI.
Evaluates evidence adequacy for downstream reconstruction pipelines:
- Single-view generative estimation (TripoSR / neural priors)
- Multi-view photogrammetry (SfM / MVS / feature matching)
- Hybrid neural fusion
Determines readiness status, hard blockers, actionable user remedies,
and estimated photogrammetry registration rate without silently downgrading user requirements.
"""

from typing import List, Optional, Dict, Any

from packages.contracts.enums import (
    ReadinessStatus,
    ReconstructionReadinessMode,
    QualityRating,
)
from packages.contracts.models import (
    EvidenceIngestionReport,
    EvidenceQualityReport,
    MultiImageAnalysisReport,
    ReconstructionReadinessReport,
)


class ReadinessAssessor:
    """Evaluates multi-modal evidence collection against reconstruction pipeline requirements."""

    def __init__(
        self,
        min_photogrammetry_images: int = 16,
        borderline_photogrammetry_images: int = 6,
        min_covisibility_density: float = 0.15,
        min_cluster_ratio: float = 0.70,
    ):
        self.min_photogrammetry_images = min_photogrammetry_images
        self.borderline_photogrammetry_images = borderline_photogrammetry_images
        self.min_covisibility_density = min_covisibility_density
        self.min_cluster_ratio = min_cluster_ratio

    def assess_readiness(
        self,
        ingestion_report: EvidenceIngestionReport,
        quality_reports: List[EvidenceQualityReport],
        multi_image_report: Optional[MultiImageAnalysisReport] = None,
        preferred_mode: Optional[ReconstructionReadinessMode] = None,
    ) -> ReconstructionReadinessReport:
        """Run comprehensive readiness assessment on ingested and audited evidence."""
        total_valid = ingestion_report.valid_files_count
        corrupt_count = ingestion_report.corrupted_files_count
        rejected_count = ingestion_report.rejected_files_count

        blockers: List[str] = []
        actionable_steps: List[str] = []
        reasons: List[str] = []

        # ---------------------------------------------------------------------
        # Case 1: Zero valid files
        # ---------------------------------------------------------------------
        if total_valid == 0:
            blockers.append("No valid, readable image or video evidence files found in input collection.")
            if corrupt_count > 0:
                blockers.append(f"{corrupt_count} file(s) failed integrity decoding (corrupted or unreadable format).")
            if rejected_count > 0:
                blockers.append(f"{rejected_count} file(s) exceeded resource limits or were rejected.")
            actionable_steps.append("Please upload valid, non-empty JPEG, PNG, or WebP photographs of the target object.")

            return ReconstructionReadinessReport(
                readiness_status=ReadinessStatus.INSUFFICIENT_EVIDENCE,
                recommended_mode=ReconstructionReadinessMode.UNSUPPORTED,
                is_single_view_feasible=False,
                is_photogrammetry_feasible=False,
                is_hybrid_feasible=False,
                readiness_reasons=["Collection contains zero usable evidence frames."],
                blockers=blockers,
                actionable_user_steps=actionable_steps,
                estimated_photogrammetry_registration_rate=0.0,
            )

        # ---------------------------------------------------------------------
        # Case 2: Exactly 1 valid file (Single View)
        # ---------------------------------------------------------------------
        if total_valid == 1:
            q = quality_reports[0] if quality_reports else None
            q_feas = q.reconstruction_feasibility if q else 0.5
            is_unusable = (q is None) or (not q.is_valid_format) or (q_feas < 0.20)

            if is_unusable:
                blockers.append("The single provided image has critical quality defects (severe blur, extreme clipping, or corruption).")
                actionable_steps.append("Reshoot the object with proper illumination, steady camera, and clear focus.")
                return ReconstructionReadinessReport(
                    readiness_status=ReadinessStatus.INSUFFICIENT_EVIDENCE,
                    recommended_mode=ReconstructionReadinessMode.UNSUPPORTED,
                    is_single_view_feasible=False,
                    is_photogrammetry_feasible=False,
                    is_hybrid_feasible=False,
                    readiness_reasons=["Single image quality is below minimal neural reconstruction threshold."],
                    blockers=blockers,
                    actionable_user_steps=actionable_steps,
                    estimated_photogrammetry_registration_rate=0.0,
                )

            # Single view is feasible for approximate generation
            reasons.append("Single photographic viewpoint provided. Routing to single-view generative neural prior (TripoSR).")
            reasons.append(f"Image quality evaluated as {q.quality_rating.value if q else 'ACCEPTABLE'} (feasibility: {q_feas:.2f}).")
            reasons.append("Multi-view photogrammetry is not feasible from a single image; requires >= 16 overlapping views.")
            actionable_steps.append("For true physical reconstruction with verified 3D metric geometry, capture 24-36 overlapping photos in an orbital ring.")

            return ReconstructionReadinessReport(
                readiness_status=ReadinessStatus.APPROXIMATE_GENERATION_ONLY,
                recommended_mode=ReconstructionReadinessMode.SINGLE_VIEW_NEURAL,
                is_single_view_feasible=True,
                is_photogrammetry_feasible=False,
                is_hybrid_feasible=False,
                readiness_reasons=reasons,
                blockers=[],
                actionable_user_steps=actionable_steps,
                estimated_photogrammetry_registration_rate=0.0,
            )

        # ---------------------------------------------------------------------
        # Case 3: Multi-image collection (total_valid >= 2)
        # ---------------------------------------------------------------------
        # Check quality distribution
        blurry_count = sum(1 for q in quality_reports if q.has_motion_blur)
        clipped_count = sum(1 for q in quality_reports if q.has_underexposure or q.has_overexposure)
        mean_feas = sum(q.reconstruction_feasibility for q in quality_reports) / len(quality_reports) if quality_reports else 0.5

        if blurry_count > total_valid * 0.40:
            reasons.append(f"High blur frequency: {blurry_count}/{total_valid} images have significant motion or optical blur.")
            actionable_steps.append("Reshoot blurry images using a steady mount and higher shutter speed (>= 1/120s).")

        # Multi-image connectivity checks
        if multi_image_report and multi_image_report.connectivity_graph:
            graph = multi_image_report.connectivity_graph
            n_images = graph.total_images
            n_edges = graph.connected_pairs_count
            largest_comp = graph.largest_component_size
            density = graph.covisibility_density
            cluster_ratio = (largest_comp / n_images) if n_images > 0 else 0.0
            n_isolated = len(graph.isolated_image_ids)

            # Estimate registration rate based on cluster ratio and quality
            est_reg_rate = float(round(min(1.0, cluster_ratio * (0.85 + 0.15 * mean_feas)), 3))

            # Sub-case 3A: Full photogrammetry readiness
            if n_images >= self.min_photogrammetry_images and cluster_ratio >= self.min_cluster_ratio and n_edges >= 20:
                reasons.append(
                    f"Strong multi-view covisibility graph: {n_edges} verified connections across {largest_comp}/{n_images} images "
                    f"({cluster_ratio*100:.1f}% primary cluster coverage, density {density*100:.1f}%)."
                )
                if n_isolated > 0:
                    reasons.append(f"{n_isolated} isolated image(s) may fail to register in bundle adjustment.")
                    actionable_steps.append(f"Verify that isolated images ({', '.join(graph.isolated_image_ids[:3])}) have visual overlap with adjacent viewpoints.")

                rec_mode = (
                    ReconstructionReadinessMode.HYBRID_NEURAL_FUSION
                    if preferred_mode == ReconstructionReadinessMode.HYBRID_NEURAL_FUSION
                    else ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY
                )

                return ReconstructionReadinessReport(
                    readiness_status=ReadinessStatus.READY_FOR_RECONSTRUCTION,
                    recommended_mode=rec_mode,
                    is_single_view_feasible=True,
                    is_photogrammetry_feasible=True,
                    is_hybrid_feasible=True,
                    readiness_reasons=reasons,
                    blockers=[],
                    actionable_user_steps=actionable_steps,
                    estimated_photogrammetry_registration_rate=est_reg_rate,
                )

            # Sub-case 3B: Moderate connectivity / borderline frame count (Attempt Registration)
            if (largest_comp >= self.borderline_photogrammetry_images and cluster_ratio >= 0.45) or (n_images >= 6 and n_edges >= 8):
                reasons.append(
                    f"Moderate visual overlap detected: {largest_comp}/{n_images} images connected in primary cluster "
                    f"with {n_edges} verified pairwise edges."
                )
                reasons.append("Photogrammetric camera registration can be attempted, but unlinked peripheral views may be dropped.")
                actionable_steps.append("Capture 6-12 transitional bridging photos with 70%+ overlap to strengthen graph connectivity.")

                return ReconstructionReadinessReport(
                    readiness_status=ReadinessStatus.ATTEMPT_REGISTRATION,
                    recommended_mode=ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY,
                    is_single_view_feasible=True,
                    is_photogrammetry_feasible=True,
                    is_hybrid_feasible=True,
                    readiness_reasons=reasons,
                    blockers=[],
                    actionable_user_steps=actionable_steps,
                    estimated_photogrammetry_registration_rate=est_reg_rate,
                )

            # Sub-case 3C: Small collection (< 6 images) -> Partial / Pairwise SfM or Single-View Prior
            if n_images < self.borderline_photogrammetry_images:
                has_two_view_pair = (n_edges >= 1) and (largest_comp >= 2)
                reasons.append(
                    f"Collection contains {n_images} images, which is below the recommended threshold for complete 360-degree photogrammetry "
                    f"(>= {self.min_photogrammetry_images} recommended, >= {self.borderline_photogrammetry_images} minimum)."
                )
                if has_two_view_pair:
                    reasons.append(
                        f"Partial pairwise covisibility detected ({n_edges} verified edge(s) connecting {largest_comp} frames). "
                        "Sparse two-view or multi-view triangulation can be attempted, but full 360-degree closed-loop surface coverage requires additional orbital viewpoints."
                    )
                    est_rate = float(round(largest_comp / n_images * 0.75, 3))
                else:
                    reasons.append("Zero verified pairwise connections with valid parallax found among frames.")
                    est_rate = 0.0

                actionable_steps.append("Capture full 360-degree orbital sequence (>= 24 images with 10-15 degree spacing) for physical photogrammetric reconstruction.")

                return ReconstructionReadinessReport(
                    readiness_status=ReadinessStatus.APPROXIMATE_GENERATION_ONLY if not has_two_view_pair else ReadinessStatus.ATTEMPT_REGISTRATION,
                    recommended_mode=ReconstructionReadinessMode.SINGLE_VIEW_NEURAL if not has_two_view_pair else ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY,
                    is_single_view_feasible=True,
                    is_photogrammetry_feasible=has_two_view_pair,
                    is_hybrid_feasible=has_two_view_pair,
                    readiness_reasons=reasons,
                    blockers=[],
                    actionable_user_steps=actionable_steps,
                    estimated_photogrammetry_registration_rate=est_rate,
                )

            # Sub-case 3D: Severe fragmentation / disconnected clusters
            blockers.append(
                f"Severe covisibility fragmentation: evidence splits into {len(graph.clusters)} disjoint clusters "
                f"with largest cluster containing only {largest_comp}/{n_images} images ({cluster_ratio*100:.1f}%)."
            )
            actionable_steps.append("Capture transitional bridging photographs between disjoint camera viewpoint clusters.")
            actionable_steps.append("Ensure each photograph shares at least 60-70% visual area with adjacent photographs.")

            return ReconstructionReadinessReport(
                readiness_status=ReadinessStatus.NEEDS_ADDITIONAL_EVIDENCE,
                recommended_mode=ReconstructionReadinessMode.UNSUPPORTED,
                is_single_view_feasible=True,
                is_photogrammetry_feasible=False,
                is_hybrid_feasible=False,
                readiness_reasons=reasons,
                blockers=blockers,
                actionable_user_steps=actionable_steps,
                estimated_photogrammetry_registration_rate=est_reg_rate,
            )

        # Fallback if no multi-image graph available
        if total_valid >= self.min_photogrammetry_images:
            status = ReadinessStatus.READY_FOR_RECONSTRUCTION
            mode = ReconstructionReadinessMode.MULTI_VIEW_PHOTOGRAMMETRY
        else:
            status = ReadinessStatus.APPROXIMATE_GENERATION_ONLY
            mode = ReconstructionReadinessMode.SINGLE_VIEW_NEURAL

        return ReconstructionReadinessReport(
            readiness_status=status,
            recommended_mode=mode,
            is_single_view_feasible=True,
            is_photogrammetry_feasible=(total_valid >= self.borderline_photogrammetry_images),
            is_hybrid_feasible=(total_valid >= self.borderline_photogrammetry_images),
            readiness_reasons=[f"Evidence contains {total_valid} valid frames."],
            blockers=[],
            actionable_user_steps=[],
            estimated_photogrammetry_registration_rate=0.5 if total_valid >= 6 else 0.0,
        )
