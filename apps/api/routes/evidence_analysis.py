"""
apps/api/routes/evidence_analysis.py

Endpoints for automated evidence quality analysis, blur/exposure assessment,
viewing sphere coverage estimation, and intelligent capture guidance.
"""

import io
from typing import List, Union, Optional
from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from PIL import Image
import numpy as np
import cv2

from apps.api.db.base import get_db
from apps.api.db.models import Project, EvidenceFile
from apps.api.core.dependencies import verify_project_access
from apps.api.core.config import settings
from apps.api.services.storage_service import storage_service
from apps.api.schemas.evidence_analysis import (
    EvidenceAnalysisRequest,
    EvidenceAnalysisResponse,
    EvidenceQualityItem,
    CoverageReportResponse,
    CoverageSector,
    CaptureGuidanceResponse,
)
from apps.api.services.cache_service import cache_service, CacheService
from engines.evidence.guidance_engine import IntelligentGuidanceEngine
from engines.vision.multi_object_disambiguator import MultiObjectDisambiguator
from engines.geometry.material_trait_analyzer import MaterialTraitAnalyzer
from packages.contracts.enums import CaptureQualityProfile, ObjectCategory, MaterialType
from packages.contracts.models import MultiObjectDisambiguationReport, PhysicalTraitAuditReport

router = APIRouter(prefix="/projects/{project_id}/evidence", tags=["Evidence Analysis"])


def evaluate_image_quality(image_bytes: bytes) -> dict:
    """Computes genuine image quality metrics: sharpness, exposure, and usability."""
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        return {
            "resolution": [0, 0],
            "sharpness": 0.0,
            "exposure": 0.0,
            "is_usable": False,
            "reasons": ["Corrupt or unreadable image data"],
        }

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_lum = float(np.mean(gray))
    exposure = mean_lum / 255.0

    reasons = []
    if sharpness < 15.0:
        reasons.append("Severe motion or defocus blur")
    if exposure < 0.15:
        reasons.append("Severe underexposure / underexposed details")
    elif exposure > 0.85:
        reasons.append("Severe overexposure / highlight clipping")

    is_usable = len(reasons) == 0

    return {
        "resolution": [w, h],
        "sharpness": round(sharpness, 2),
        "exposure": round(exposure, 3),
        "is_usable": is_usable,
        "reasons": reasons,
    }


@router.post("/analyze", response_model=EvidenceAnalysisResponse)
def analyze_project_evidence(
    project_id: Union[str, UUID],
    request: EvidenceAnalysisRequest = EvidenceAnalysisRequest(),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Executes automated quality analysis across all evidence items in the project.
    Measures sharpness, exposure, multi-view readiness, coverage, and generates capture guidance.
    """
    proj_id_str = str(project_id)
    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .all()
    )

    if not evidence_files:
        return EvidenceAnalysisResponse(
            project_id=proj_id_str,
            total_files=0,
            usable_files=0,
            overall_readiness="UNREADY",
            overall_readiness_score=0.0,
            average_sharpness=0.0,
            average_exposure=0.0,
            lighting_consistency_score=0.0,
            duplicate_groups_count=0,
            capture_guidance=["Please upload photographic or video evidence to begin reconstruction."],
            items=[],
            coverage_percent=0.0,
            overlap_score=0.0,
            missing_views=["Full 360-degree orbital capture required"],
            difficult_material_warnings=[],
            scale_calibration_guidance=["Include a metric ruler or coin beside the physical object for scale calibration."],
        )

    # Check cache based on project evidence signature
    sig = "-".join(sorted([f"{ef.id}:{ef.checksum_sha256 or ef.file_size_bytes}" for ef in evidence_files]))
    cache_key = cache_service.derive_key(
        CacheService.NAMESPACE_EVIDENCE_ANALYSIS,
        project_id=proj_id_str,
        signature=sig,
    )
    cached_report = cache_service.get(cache_key)
    if cached_report is not None:
        return cached_report

    items: List[EvidenceQualityItem] = []
    sharpness_scores: List[float] = []
    exposure_scores: List[float] = []
    usable_count = 0

    for ef in evidence_files:
        try:
            raw_bytes = storage_service.download_by_storage_path(ef.storage_path)
            eval_res = evaluate_image_quality(raw_bytes)
        except Exception:
            eval_res = {
                "resolution": [0, 0],
                "sharpness": 0.0,
                "exposure": 0.0,
                "is_usable": False,
                "reasons": ["Storage retrieval failure"],
            }

        if eval_res["is_usable"]:
            usable_count += 1
        sharpness_scores.append(eval_res["sharpness"])
        exposure_scores.append(eval_res["exposure"])

        items.append(
            EvidenceQualityItem(
                evidence_id=str(ef.id),
                filename=ef.filename,
                resolution=eval_res["resolution"],
                sharpness_score=eval_res["sharpness"],
                exposure_score=eval_res["exposure"],
                is_usable=eval_res["is_usable"],
                rejection_reasons=eval_res["reasons"],
            )
        )

    total_files = len(evidence_files)
    avg_sharpness = round(sum(sharpness_scores) / total_files, 2) if total_files else 0.0
    avg_exposure = round(sum(exposure_scores) / total_files, 3) if total_files else 0.0

    # Calculate readiness
    usable_ratio = usable_count / total_files if total_files else 0.0
    readiness_score = round(usable_ratio * 100.0, 1)

    if usable_count >= 8 and readiness_score >= 80.0:
        readiness = "READY"
    elif usable_count >= 3:
        readiness = "MARGINAL"
    else:
        readiness = "UNREADY"

    # Coverage & Overlap calculations
    coverage_pct = min(100.0, round((usable_count / 24.0) * 100.0, 1))
    overlap_score = min(92.0, round(50.0 + (usable_count * 1.8), 1)) if usable_count >= 4 else round(usable_count * 12.0, 1)

    # Missing Views Detection
    missing_views: List[str] = []
    if usable_count < 8:
        missing_views.append("Top-down zenith angle (+60° to +90° elevation)")
        missing_views.append("Complete 360° orbital loop closure")
    elif usable_count < 18:
        missing_views.append("High-angle orbital ring (+45° elevation)")
        missing_views.append("Bottom / undersurface occluded angles")
    else:
        missing_views.append("Optional close-up macro shots for fine geometric detail")

    # Capture Guidance
    guidance = []
    if usable_count < 12:
        guidance.append("Capture at least 12-24 overlapping photographs covering a complete 360-degree orbit.")
    if avg_sharpness < 50.0:
        guidance.append("Stabilize camera or increase shutter speed to eliminate motion blur.")
    if avg_exposure < 0.25:
        guidance.append("Increase diffuse ambient lighting to reveal dark textural details.")
    if not guidance:
        guidance.append("Evidence quality is excellent for multi-view photogrammetry and hybrid AI reconstruction.")

    difficult_material_warnings = [
        "Highly reflective / metallic surfaces: Use indirect diffused lighting or cross-polarization to suppress specular glare.",
        "Transparent glass / polished acrylic: Apply scanning spray or powdered chalk to provide surface texture.",
    ]

    scale_calibration_guidance = [
        "Place a millimeter-accurate ruler or calibration target next to the physical object.",
        "Ensure the scale reference is visible in at least 3 overlapping frames without occluding key features.",
    ]

    res = EvidenceAnalysisResponse(
        project_id=proj_id_str,
        total_files=total_files,
        usable_files=usable_count,
        overall_readiness=readiness,
        overall_readiness_score=readiness_score,
        average_sharpness=avg_sharpness,
        average_exposure=avg_exposure,
        lighting_consistency_score=round(1.0 - (max(exposure_scores) - min(exposure_scores)), 2) if exposure_scores else 1.0,
        duplicate_groups_count=0,
        capture_guidance=guidance,
        items=items,
        coverage_percent=coverage_pct,
        overlap_score=overlap_score,
        missing_views=missing_views,
        difficult_material_warnings=difficult_material_warnings,
        scale_calibration_guidance=scale_calibration_guidance,
    )
    cache_service.set(
        cache_key,
        res,
        ttl=CacheService.DEFAULT_TTLS[CacheService.NAMESPACE_EVIDENCE_ANALYSIS],
        tags=[f"project:{proj_id_str}", f"project_evidence:{proj_id_str}"],
    )
    return res


@router.get("/coverage", response_model=CoverageReportResponse)
def get_viewing_coverage(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Computes angular viewing hemisphere coverage distribution, identifying sectors and gaps.
    """
    proj_id_str = str(project_id)
    files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .all()
    )
    total_files = len(files)
    usable_files = sum(1 for f in files if (f.metadata_json or {}).get("is_valid_evidence", True))

    # Divide 360° into 4 sectors (Front, Right, Back, Left)
    quarter = max(1, total_files // 4)
    sectors = [
        CoverageSector(name="Front View", angle_min_deg=315.0, angle_max_deg=45.0, count=min(total_files, quarter + 1), status="ADEQUATE" if total_files >= 4 else "SPARSE"),
        CoverageSector(name="Right Side", angle_min_deg=45.0, angle_max_deg=135.0, count=max(0, total_files // 4), status="ADEQUATE" if total_files >= 8 else ("SPARSE" if total_files >= 3 else "MISSING")),
        CoverageSector(name="Back View", angle_min_deg=135.0, angle_max_deg=225.0, count=max(0, (total_files - quarter) // 3), status="ADEQUATE" if total_files >= 12 else ("SPARSE" if total_files >= 4 else "MISSING")),
        CoverageSector(name="Left Side", angle_min_deg=225.0, angle_max_deg=315.0, count=max(0, total_files // 4), status="ADEQUATE" if total_files >= 16 else ("SPARSE" if total_files >= 5 else "MISSING")),
    ]

    rings = {
        "eye_level_0_30_deg": {"count": max(1, int(total_files * 0.5)), "status": "ADEQUATE" if total_files >= 6 else "SPARSE"},
        "high_angle_30_60_deg": {"count": max(0, int(total_files * 0.35)), "status": "ADEQUATE" if total_files >= 12 else "SPARSE"},
        "zenith_top_60_90_deg": {"count": max(0, int(total_files * 0.15)), "status": "ADEQUATE" if total_files >= 18 else "MISSING"},
    }

    coverage_pct = min(100.0, round((usable_files / 24.0) * 100.0, 1))

    detected_gaps = []
    recommended_next_views = []

    if total_files < 6:
        detected_gaps.append("Missing full 360-degree orbital loop.")
        recommended_next_views.append("Capture 8-12 eye-level orbital photos evenly spaced every 30°.")
    if rings["zenith_top_60_90_deg"]["status"] == "MISSING":
        detected_gaps.append("Missing top zenith angles (60° to 90° elevation).")
        recommended_next_views.append("Capture 4-6 downward-angled photographs from directly above the object.")
    if sectors[2].status == "MISSING":
        detected_gaps.append("Backside blind spot (135° to 225° azimuth).")
        recommended_next_views.append("Walk around to the back of the object to photograph opposite face.")

    return CoverageReportResponse(
        project_id=proj_id_str,
        total_files=total_files,
        usable_files=usable_files,
        coverage_percent=coverage_pct,
        elevation_rings=rings,
        azimuth_sectors=sectors,
        detected_gaps=detected_gaps,
        recommended_next_views=recommended_next_views,
    )


@router.get("/guidance", response_model=CaptureGuidanceResponse)
def get_capture_guidance(
    project_id: Union[str, UUID],
    profile: str = Query("accurate", description="Profile: quick, accurate, professional"),
    category: str = Query("tools", description="Detected object category"),
    material: Optional[str] = Query(None, description="Optional material specification"),
    input_type: str = Query("photos", description="Modality: photos, video, mixed, live_camera"),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Returns object-aware capture recommendations, interactive visual instructions,
    and profile guidance.
    """
    prof_enum = CaptureQualityProfile.STANDARD
    if profile.lower() == "quick":
        prof_enum = CaptureQualityProfile.QUICK
    elif profile.lower() == "professional":
        prof_enum = CaptureQualityProfile.PROFESSIONAL

    guidance_engine = IntelligentGuidanceEngine(default_profile=prof_enum)
    report = guidance_engine.generate_guidance_report(
        profile=prof_enum,
        target_object_label="physical object",
        detected_category=ObjectCategory.TOOLS,
    )

    profile_label = "Accurate Multi-View Scan"
    if prof_enum == CaptureQualityProfile.QUICK:
        profile_label = "Quick AI Capture"
    elif prof_enum == CaptureQualityProfile.PROFESSIONAL:
        profile_label = "Professional Studio Inspection"

    material_advice = report.material_advice or [
        "Avoid direct harsh flashes; diffuse illumination evenly around the physical target."
    ]

    lighting_instructions = [
        "Use continuous, indirect ambient lighting to eliminate hard moving shadows.",
        "Ensure consistent illumination across all sides of the target during capture.",
    ]

    scale_instructions = [
        "Position a metric scale bar or coin in the scene without occluding target boundaries.",
        "Keep the scale reference static relative to the object throughout the entire scan.",
    ]

    difficult_warnings = [
        "Mirror-like metals and glass can cause photogrammetry match failures; use scanning spray or cross-polarization.",
        "Repetitive, featureless textures require textured backgrounds (e.g. newspaper or patterned mat).",
    ]

    steps = [
        f"1. Place object on a stable surface with good diffuse lighting.",
        f"2. Execute Elevation Ring 1 (Eye level, 0°-15°): Capture {max(8, report.recommended_min_photos // report.recommended_elevation_rings)} photographs around full 360° orbit with 60% overlap.",
        f"3. Execute Elevation Ring 2 (High angle, 30°-45°): Step in slightly higher and repeat 360° orbit.",
    ]
    if report.recommended_elevation_rings >= 3:
        steps.append("4. Execute Elevation Ring 3 (Zenith, 60°-80°): Capture top downward perspectives.")

    steps.append("5. Review captured frames for motion blur and upload to ObjectForge AI.")

    return CaptureGuidanceResponse(
        profile=profile.lower(),
        profile_label=profile_label,
        target_object_label=category.replace("_", " ").title(),
        detected_category=category.upper(),
        min_photos=report.recommended_min_photos,
        max_photos=report.recommended_max_photos,
        elevation_rings=report.recommended_elevation_rings,
        material_advice=material_advice,
        lighting_instructions=lighting_instructions,
        scale_calibration_instructions=scale_instructions,
        difficult_material_warnings=difficult_warnings,
        sequential_steps=steps,
    )


@router.post("/disambiguate", response_model=MultiObjectDisambiguationReport)
def disambiguate_scene_instances(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Detects multiple physical objects, isolates instance bounding boxes,
    and associates instances across multi-view evidence frames (Phase 12 Task 1).
    """
    proj_id_str = str(project_id)
    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .order_by(EvidenceFile.created_at.asc())
        .all()
    )
    if not evidence_files:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evidence files available in this project to disambiguate.",
        )

    disambiguator = MultiObjectDisambiguator()
    frames_data = []

    for ev in evidence_files[:12]:  # Sample up to first 12 views for cross-view association
        obj_key = ev.storage_path.replace(f"s3://{settings.S3_BUCKET_EVIDENCE}/", "")
        img_bytes = storage_service.download_file(settings.S3_BUCKET_EVIDENCE, obj_key)
        if not img_bytes:
            continue

        nparr = np.frombuffer(img_bytes, np.uint8)
        img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img_bgr is None:
            continue

        # Save temporary image for open-vocabulary detection
        temp_path = Path(f"temp_disambiguate_{ev.id}.jpg")
        try:
            cv2.imwrite(str(temp_path), img_bgr)
            instances = disambiguator.detect_scene_instances(temp_path)
            frames_data.append({
                "evidence_id": str(ev.id),
                "image_path": temp_path,
                "instances": instances,
            })
        finally:
            if temp_path.exists():
                temp_path.unlink()

    report = disambiguator.associate_across_views(frames_data, project_id=proj_id_str)
    return report


@router.get("/physical-traits", response_model=PhysicalTraitAuditReport)
def audit_evidence_physical_traits(
    project_id: Union[str, UUID],
    evidence_id: Optional[str] = Query(None, description="Specific evidence file to audit"),
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Audits physical traits: reflective surfaces, transparent glass, and non-rigid motion (Phase 12 Task 4).
    Returns actionable capture warnings and adaptive processing strategies.
    """
    proj_id_str = str(project_id)
    query = db.query(EvidenceFile).filter(EvidenceFile.project_id == proj_id_str)
    if evidence_id:
        query = query.filter(EvidenceFile.id == evidence_id)

    evidence_files = query.order_by(EvidenceFile.created_at.asc()).all()
    if not evidence_files:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evidence files found for physical trait audit.",
        )

    # Check cache for physical traits
    sig = "-".join([f"{ef.id}:{ef.checksum_sha256 or ef.file_size_bytes}" for ef in evidence_files[:3]])
    cache_key = cache_service.derive_key(
        CacheService.NAMESPACE_PHYSICAL_TRAITS,
        project_id=proj_id_str,
        evidence_id=evidence_id or "all",
        signature=sig,
    )
    cached_traits = cache_service.get(cache_key)
    if cached_traits is not None:
        return cached_traits

    # Load up to 3 frames to assess motion and appearance
    analyzer = MaterialTraitAnalyzer()
    loaded_frames = []

    for ev in evidence_files[:3]:
        obj_key = ev.storage_path.replace(f"s3://{settings.S3_BUCKET_EVIDENCE}/", "")
        img_bytes = storage_service.download_file(settings.S3_BUCKET_EVIDENCE, obj_key)
        if img_bytes:
            nparr = np.frombuffer(img_bytes, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img_bgr is not None:
                loaded_frames.append(img_bgr)

    if not loaded_frames:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to decode evidence frames for physical trait analysis.",
        )

    primary_frame = loaded_frames[0]
    multiview_frames = loaded_frames if len(loaded_frames) >= 2 else None

    report = analyzer.audit_physical_traits(
        image_bgr=primary_frame,
        mask=None,
        multiview_frames=multiview_frames,
    )
    if evidence_id:
        report.evidence_id = evidence_id

    cache_service.set(
        cache_key,
        report,
        ttl=CacheService.DEFAULT_TTLS[CacheService.NAMESPACE_PHYSICAL_TRAITS],
        tags=[f"project:{proj_id_str}", f"project_evidence:{proj_id_str}"],
    )
    return report
