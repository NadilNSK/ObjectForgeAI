'use client';

import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  Sparkles,
  Eye,
  Activity,
  ShieldAlert,
} from 'lucide-react';
import { apiClient, PhysicalTraitAuditReport } from '@/lib/api-client';

interface PhysicalTraitsBadgeProps {
  projectId: string;
}

export default function PhysicalTraitsBadge({ projectId }: PhysicalTraitsBadgeProps) {
  const [traits, setTraits] = useState<PhysicalTraitAuditReport | null>(null);

  useEffect(() => {
    if (!projectId) return;
    apiClient
      .getPhysicalTraits(projectId)
      .then((data) => setTraits(data))
      .catch(() => {});
  }, [projectId]);

  if (!traits) {
    return (
      <div
        className="px-2.5 py-1.5 bg-surface-elevated/40 border border-border/60 rounded-xl flex items-center justify-between text-[10px] text-foreground-muted font-mono"
        data-testid="physical-traits-badge"
      >
        <span className="flex items-center space-x-1.5">
          <Sparkles className="w-3 h-3 text-secondary" />
          <span>Physical Trait Audit</span>
        </span>
        <span className="text-emerald-400 font-semibold">Standard Material</span>
      </div>
    );
  }

  const hasChallengingTrait = traits.is_reflective || traits.is_transparent || traits.is_flexible_or_moving;
  if (!hasChallengingTrait) {
    return (
      <div
        className="px-2.5 py-1.5 bg-surface-elevated/40 border border-border/60 rounded-xl flex items-center justify-between text-[10px] text-foreground-muted font-mono"
        data-testid="physical-traits-badge"
      >
        <span className="flex items-center space-x-1.5">
          <Sparkles className="w-3 h-3 text-secondary" />
          <span>Physical Trait Audit</span>
        </span>
        <span className="text-emerald-400 font-semibold">Standard Material</span>
      </div>
    );
  }

  return (
    <div
      className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl space-y-2 text-amber-200 text-xs"
      data-testid="physical-traits-badge"
    >
      <div className="flex items-center space-x-2 text-amber-300 font-semibold text-[11px]">
        <ShieldAlert className="w-4 h-4 text-amber-400" />
        <span>Challenging Physical Traits Detected</span>
      </div>

      <div className="flex flex-wrap gap-1.5 font-mono text-[9px]">
        {traits.is_reflective && (
          <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-semibold">
            REFLECTIVE / SPECULAR ({Math.round(traits.reflectivity_score * 100)}%)
          </span>
        )}
        {traits.is_transparent && (
          <span className="px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 font-semibold">
            TRANSPARENT / GLASS ({Math.round(traits.transparency_score * 100)}%)
          </span>
        )}
        {traits.is_flexible_or_moving && (
          <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 font-semibold">
            NON-RIGID / MOVING ({Math.round(traits.non_rigid_motion_score * 100)}%)
          </span>
        )}
      </div>

      {traits.capture_warnings.length > 0 && (
        <p className="text-[10px] text-amber-100/80 leading-tight">
          {traits.capture_warnings[0]}
        </p>
      )}

      {traits.recommended_interventions.length > 0 && (
        <div className="text-[10px] font-mono text-secondary pt-0.5">
          Tip: {traits.recommended_interventions[0]}
        </div>
      )}
    </div>
  );
}
