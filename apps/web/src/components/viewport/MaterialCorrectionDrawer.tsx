'use client';

import React, { useState } from 'react';
import {
  Sparkles,
  Sliders,
  CheckCircle2,
  RefreshCw,
  AlertCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiClient, MaterialCorrectionRequest } from '@/lib/api-client';

interface MaterialCorrectionDrawerProps {
  projectId: string;
  assetId: string;
  onMaterialsUpdated?: () => void;
}

export default function MaterialCorrectionDrawer({
  projectId,
  assetId,
  onMaterialsUpdated,
}: MaterialCorrectionDrawerProps) {
  const [expanded, setExpanded] = useState(false);
  const [roughness, setRoughness] = useState<number>(0.45);
  const [metallic, setMetallic] = useState<number>(0.10);
  const [normalStrength, setNormalStrength] = useState<number>(1.5);
  const [aoStrength, setAoStrength] = useState<number>(1.0);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const handleApply = async () => {
    if (!projectId || !assetId) return;
    setIsSubmitting(true);
    setStatusMsg(null);
    try {
      const payload: MaterialCorrectionRequest = {
        roughness_override: roughness,
        metallic_override: metallic,
        normal_strength_override: normalStrength,
        ao_strength_override: aoStrength,
      };
      await apiClient.correctAssetMaterials(projectId, assetId, payload);
      setStatusMsg('PBR maps successfully re-baked with calibrated overrides!');
      if (onMaterialsUpdated) onMaterialsUpdated();
      setTimeout(() => setStatusMsg(null), 4000);
    } catch (err: any) {
      setStatusMsg(`Error: ${err.message || 'Failed to update materials'}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="bg-surface-elevated/90 border border-border rounded-xl overflow-hidden text-xs select-none shadow-sm"
      data-testid="material-correction-drawer"
    >
      <div
        className="p-3 flex items-center justify-between cursor-pointer hover:bg-surface transition"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center space-x-2">
          <Sparkles className="w-4 h-4 text-primary" />
          <span className="font-semibold text-foreground text-[11px]">
            Material Estimation & PBR Correction
          </span>
        </div>
        <div className="flex items-center space-x-2">
          <span className="text-[10px] font-mono text-foreground-muted">
            R: {roughness.toFixed(2)} • M: {metallic.toFixed(2)}
          </span>
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </div>
      </div>

      {expanded && (
        <div className="p-3 pt-0 border-t border-border/50 space-y-3">
          {statusMsg && (
            <div
              className={`p-2.5 rounded-lg text-[10px] flex items-center space-x-1.5 ${
                statusMsg.startsWith('Error')
                  ? 'bg-rose-500/10 border border-rose-500/20 text-rose-300'
                  : 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-300'
              }`}
            >
              <CheckCircle2 className="w-3.5 h-3.5 flex-shrink-0" />
              <span>{statusMsg}</span>
            </div>
          )}

          {/* Roughness Slider */}
          <div className="space-y-1">
            <div className="flex justify-between text-[10px] font-mono">
              <span className="text-foreground-muted">Microfacet Roughness (±0.08)</span>
              <span className="text-foreground font-semibold">{roughness.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min="0.0"
              max="1.0"
              step="0.05"
              value={roughness}
              onChange={(e) => setRoughness(parseFloat(e.target.value))}
              className="w-full accent-primary h-1 bg-border rounded-lg"
            />
          </div>

          {/* Metalness Slider */}
          <div className="space-y-1">
            <div className="flex justify-between text-[10px] font-mono">
              <span className="text-foreground-muted">Metalness / Conductivity (±0.05)</span>
              <span className="text-foreground font-semibold">{metallic.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min="0.0"
              max="1.0"
              step="0.05"
              value={metallic}
              onChange={(e) => setMetallic(parseFloat(e.target.value))}
              className="w-full accent-primary h-1 bg-border rounded-lg"
            />
          </div>

          {/* Normal Relief Strength */}
          <div className="space-y-1">
            <div className="flex justify-between text-[10px] font-mono">
              <span className="text-foreground-muted">Normal Map Gradient Strength</span>
              <span className="text-foreground font-semibold">{normalStrength.toFixed(1)}x</span>
            </div>
            <input
              type="range"
              min="0.5"
              max="4.0"
              step="0.1"
              value={normalStrength}
              onChange={(e) => setNormalStrength(parseFloat(e.target.value))}
              className="w-full accent-secondary h-1 bg-border rounded-lg"
            />
          </div>

          <button
            type="button"
            onClick={handleApply}
            disabled={isSubmitting}
            className="w-full py-1.5 bg-primary hover:bg-primary-hover text-white rounded-xl font-semibold flex items-center justify-center space-x-1.5 shadow-sm transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isSubmitting ? 'animate-spin' : ''}`} />
            <span>{isSubmitting ? 'Re-baking Textures...' : 'Apply & Re-bake PBR Maps'}</span>
          </button>
        </div>
      )}
    </div>
  );
}
