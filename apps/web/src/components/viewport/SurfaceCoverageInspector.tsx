'use client';

import React, { useState, useEffect } from 'react';
import {
  Compass,
  AlertTriangle,
  Camera,
  RefreshCw,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Layers,
} from 'lucide-react';
import { apiClient, MissingSurfaceReport, RecaptureRecommendationItem } from '@/lib/api-client';

interface SurfaceCoverageInspectorProps {
  projectId: string;
  assetId: string;
}

export default function SurfaceCoverageInspector({
  projectId,
  assetId,
}: SurfaceCoverageInspectorProps) {
  const [report, setReport] = useState<MissingSurfaceReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(true);

  useEffect(() => {
    if (!projectId || !assetId) return;
    setIsLoading(true);
    apiClient
      .getAssetCoverage(projectId, assetId)
      .then((data) => setReport(data))
      .catch((err: any) => setError(err.message || 'Failed to load surface coverage'))
      .finally(() => setIsLoading(false));
  }, [projectId, assetId]);

  if (isLoading) {
    return (
      <div className="p-3 bg-surface-elevated/80 border border-border rounded-xl text-xs text-foreground-muted flex items-center space-x-2 font-mono">
        <RefreshCw className="w-3.5 h-3.5 animate-spin text-secondary" />
        <span>Auditing 3D camera ray visibility...</span>
      </div>
    );
  }

  if (!report) return null;

  const observedPct = Math.round((1.0 - report.unobserved_ratio) * 100);

  return (
    <div
      className="bg-surface-elevated/90 border border-border rounded-xl overflow-hidden text-xs select-none shadow-sm"
      data-testid="surface-coverage-inspector"
    >
      {/* Title Bar */}
      <div
        className="p-3 flex items-center justify-between cursor-pointer hover:bg-surface transition"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center space-x-2">
          <Compass className="w-4 h-4 text-secondary" />
          <span className="font-semibold text-foreground text-[11px]">
            Surface Coverage & Recapture Guidance
          </span>
        </div>
        <div className="flex items-center space-x-2">
          <span
            className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold ${
              observedPct >= 85
                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
            }`}
          >
            {observedPct}% Observed
          </span>
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </div>
      </div>

      {expanded && (
        <div className="p-3 pt-0 border-t border-border/50 space-y-3">
          {/* Surface Area Breakdown */}
          <div className="grid grid-cols-2 gap-2 font-mono text-[10px] pt-2">
            <div className="bg-surface p-2 rounded-lg border border-border">
              <span className="text-foreground-muted block">Observed Area</span>
              <span className="font-bold text-emerald-400">
                {report.observed_surface_area_cm2.toFixed(1)} cm²
              </span>
            </div>
            <div className="bg-surface p-2 rounded-lg border border-border">
              <span className="text-foreground-muted block">Unobserved / Occluded</span>
              <span className="font-bold text-amber-400">
                {report.unobserved_surface_area_cm2.toFixed(1)} cm²
              </span>
            </div>
          </div>

          {/* Recapture Recommendations */}
          {report.recommendations.length > 0 ? (
            <div className="space-y-2">
              <span className="font-semibold text-foreground-muted text-[10px] uppercase tracking-wider block">
                Targeted Recapture Instructions ({report.recommendations.length})
              </span>
              <div className="space-y-1.5">
                {report.recommendations.map((rec, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 bg-amber-500/10 border border-amber-500/30 rounded-xl space-y-1 text-amber-200"
                  >
                    <div className="flex items-center justify-between font-mono text-[10px] font-semibold text-amber-300">
                      <span className="flex items-center space-x-1">
                        <Camera className="w-3 h-3 text-amber-400" />
                        <span>{rec.direction_label}</span>
                      </span>
                      <span>
                        Az: {rec.azimuth_degrees}° | El: {rec.elevation_degrees}°
                      </span>
                    </div>
                    <p className="text-[10px] leading-tight text-amber-100/90">
                      {rec.actionable_tip}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 rounded-xl text-emerald-300 flex items-center space-x-2 text-[11px]">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
              <span>Full 360° photographic coverage verified with no significant occluded regions.</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
