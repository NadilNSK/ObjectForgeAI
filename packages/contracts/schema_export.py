"""
packages/contracts/schema_export.py

Utility to export JSON schemas for all versioned contracts.
Used to generate TypeScript type definitions for the Next.js frontend.
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts import models

CONTRACT_CLASSES = [
    models.EvidenceItem,
    models.EvidenceCollection,
    models.ObjectDetection,
    models.ObjectComponent,
    models.ObjectCharacteristicItem,
    models.ObjectCharacteristics,
    models.MaterialEstimate,
    models.TargetSelection,
    models.ObjectAnalysis,
    models.SegmentationPrompt,
    models.SegmentationCandidate,
    models.MaskArtifact,
    models.MaskRevision,
    models.MaskQualityReport,
    models.ForegroundExtractionResult,
    models.SegmentationResult,
    models.AdaptiveEngineSelection,
    models.SegmentationSuitabilityReport,
    models.SegmentationRequest,
    models.SegmentationBatchResult,
    models.TrackingResult,
    models.EvidenceQualityReport,
    models.CaptureRecommendation,
    models.CameraPose,
    models.CoverageReport,
    models.ReconstructionPlan,
    models.ReconstructionRequest,
    models.ProvenanceBreakdown,
    models.ReconstructionResult,
    models.AssetQualityReport,
    models.ExportedAsset,
    models.VisionInferenceResult,
    models.EvidenceIngestionItemReport,
    models.EvidenceIngestionReport,
    models.PairwiseMatch,
    models.ConnectivityCluster,
    models.ConnectivityGraphReport,
    models.LightingConsistencyReport,
    models.MultiImageAnalysisReport,
    models.CaptureGuidanceReport,
    models.ReconstructionReadinessReport,
    models.UnifiedEvidenceReport,
    models.SparsePoint,
    models.SparseReconstructionResult,
    models.DensePoint,
    models.MeshGeometryMetrics,
    models.DenseReconstructionResult,
    models.TextureAtlasInfo,
    models.TexturedReconstructionResult,
    models.VideoMetadata,
    models.KeyframeInfo,
    models.VideoReconstructionResult,
    models.HybridAlignmentMetrics,
    models.GeometryComparisonMetrics,
    models.HybridReconstructionResult,
    models.MeshTopologyReport,
    models.LODLevelInfo,
    models.PBRMaterialSet,
    models.AssetOptimizationResult,
    models.AccuracyMetricSet,
    models.PhotometricMetricSet,
    models.ReconstructionModeBenchmarkResult,
    models.AccuracyBenchmarkReport,
]


def export_all_schemas(output_dir: Path) -> Dict[str, Any]:
    """Generate and write individual JSON Schema files for all contract models."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}

    for cls in CONTRACT_CLASSES:
        schema = cls.model_json_schema()
        name = cls.__name__
        filepath = output_dir / f"{name}.schema.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(schema, f, indent=2)
        manifest[name] = schema

    manifest_path = output_dir / "contracts_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent.parent / "artifacts" / "contracts_schemas"
    schemas = export_all_schemas(out)
    print(f"Exported {len(schemas)} JSON schemas to: {out}")
