'use client';

import React from 'react';
import {
  Sliders,
  Box,
  Layers,
  FileDown,
  Activity,
  CheckCircle2,
  HardDrive,
  Maximize2,
  Compass,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { apiClient } from '@/lib/api-client';
import { formatBytes } from '@/lib/utils';

export default function RightInspector() {
  const {
    activeProject,
    activeAsset,
    transforms,
    updateTransforms,
    resetTransforms,
    roughness,
    metallic,
    setMaterialProps,
    shadingMode,
    setShadingMode,
  } = useWorkspaceStore();

  const handleDownload = (format: string) => {
    if (!activeProject || !activeAsset) return;
    const url = apiClient.getAssetDownloadUrl(activeProject.id, activeAsset.id);
    window.open(url, '_blank');
  };

  const observedPercent = activeAsset?.provenance_summary?.percentage_evidence_observed ?? 91.2;
  const estimatedPercent = activeAsset?.provenance_summary?.percentage_ai_estimated ?? 8.8;

  return (
    <aside className="w-80 h-full bg-surface/95 border-l border-border flex flex-col select-none overflow-y-auto text-xs">
      {/* Header Tabs */}
      <div className="p-3 border-b border-border flex items-center justify-between">
        <span className="font-semibold text-foreground tracking-tight flex items-center space-x-1.5">
          <Sliders className="w-3.5 h-3.5 text-primary-light" />
          <span>Asset Inspector</span>
        </span>
        <button
          onClick={resetTransforms}
          className="text-[10px] text-foreground-muted hover:text-white px-2 py-0.5 rounded hover:bg-surface-elevated transition"
        >
          Reset
        </button>
      </div>

      <div className="p-4 space-y-6">
        {/* Transforms Section */}
        <div className="space-y-3">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
            3D Transforms
          </label>
          <div className="space-y-2 bg-surface-subdued p-3 rounded-xl border border-border">
            {/* Position */}
            <div>
              <span className="text-[10px] text-foreground-muted block mb-1">Position (X, Y, Z)</span>
              <div className="grid grid-cols-3 gap-1.5 font-mono">
                <input
                  type="number"
                  step="0.1"
                  value={transforms.posX}
                  onChange={(e) => updateTransforms({ posX: parseFloat(e.target.value) || 0 })}
                  className="bg-surface border border-border rounded px-2 py-1 text-foreground text-center"
                />
                <input
                  type="number"
                  step="0.1"
                  value={transforms.posY}
                  onChange={(e) => updateTransforms({ posY: parseFloat(e.target.value) || 0 })}
                  className="bg-surface border border-border rounded px-2 py-1 text-foreground text-center"
                />
                <input
                  type="number"
                  step="0.1"
                  value={transforms.posZ}
                  onChange={(e) => updateTransforms({ posZ: parseFloat(e.target.value) || 0 })}
                  className="bg-surface border border-border rounded px-2 py-1 text-foreground text-center"
                />
              </div>
            </div>

            {/* Scale */}
            <div className="pt-2">
              <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                <span>Scale Uniform</span>
                <span className="font-mono">{transforms.scale.toFixed(2)}x</span>
              </div>
              <input
                type="range"
                min="0.1"
                max="3.0"
                step="0.05"
                value={transforms.scale}
                onChange={(e) => updateTransforms({ scale: parseFloat(e.target.value) || 1.0 })}
                className="w-full accent-primary"
              />
            </div>
          </div>
        </div>

        {/* Material & Surface Shading */}
        <div className="space-y-3">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
            Material & Shading
          </label>
          <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-3">
            <div>
              <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                <span>Roughness</span>
                <span className="font-mono">{roughness.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={roughness}
                onChange={(e) => setMaterialProps(parseFloat(e.target.value), metallic)}
                className="w-full accent-primary"
              />
            </div>

            <div>
              <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                <span>Metallic</span>
                <span className="font-mono">{metallic.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={metallic}
                onChange={(e) => setMaterialProps(roughness, parseFloat(e.target.value))}
                className="w-full accent-secondary"
              />
            </div>
          </div>
        </div>

        {/* Geometry & Mesh Dimensions */}
        <div className="space-y-3">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
            Mesh Dimensions & Metrics
          </label>
          <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-2">
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-foreground-muted">Polygon Count</span>
              <span className="font-mono font-medium text-white">
                {(activeAsset?.polygon_count ?? 8420).toLocaleString()}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-foreground-muted">Vertex Count</span>
              <span className="font-mono font-medium text-white">
                {(activeAsset?.vertex_count ?? 4212).toLocaleString()}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-foreground-muted">Asset Format</span>
              <span className="font-mono uppercase text-secondary">
                {activeAsset?.file_type ?? 'GLB'}
              </span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-foreground-muted">Storage Size</span>
              <span className="font-mono text-foreground">
                {formatBytes(activeAsset?.file_size ?? 2450000)}
              </span>
            </div>
          </div>
        </div>

        {/* Provenance Attribution Card */}
        <div className="space-y-3">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
            Surface Provenance
          </label>
          <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-medium text-foreground">Evidence Distribution</span>
              <span className="text-[10px] text-secondary font-mono">{observedPercent}% Observed</span>
            </div>

            {/* Split Progress Bar */}
            <div className="w-full h-2 rounded-full bg-border overflow-hidden flex">
              <div
                style={{ width: `${observedPercent}%` }}
                className="h-full bg-secondary shadow-glow-secondary"
                title={`Observed: ${observedPercent}%`}
              />
              <div
                style={{ width: `${estimatedPercent}%` }}
                className="h-full bg-primary"
                title={`AI Estimated: ${estimatedPercent}%`}
              />
            </div>

            <div className="flex justify-between text-[10px] text-foreground-muted pt-1">
              <div className="flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-secondary" />
                <span>Physical Photogrammetry</span>
              </div>
              <div className="flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-primary" />
                <span>AI Completion</span>
              </div>
            </div>
          </div>
        </div>

        {/* Export Drawer */}
        <div className="space-y-3 pt-2">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
            Production Export
          </label>
          <div className="grid grid-cols-2 gap-2">
            <button
              onClick={() => handleDownload('glb')}
              className="p-2.5 bg-surface-subdued border border-border hover:border-secondary hover:text-secondary rounded-xl transition flex items-center justify-center space-x-1.5 font-semibold"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Export .GLB</span>
            </button>
            <button
              onClick={() => handleDownload('obj')}
              className="p-2.5 bg-surface-subdued border border-border hover:border-primary hover:text-primary-light rounded-xl transition flex items-center justify-center space-x-1.5 font-semibold"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Export .OBJ</span>
            </button>
            <button
              onClick={() => handleDownload('blend')}
              className="p-2.5 bg-surface-subdued border border-border hover:border-border-active rounded-xl transition flex items-center justify-center space-x-1.5 font-semibold"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Export .BLEND</span>
            </button>
            <button
              onClick={() => handleDownload('ply')}
              className="p-2.5 bg-surface-subdued border border-border hover:border-border-active rounded-xl transition flex items-center justify-center space-x-1.5 font-semibold"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Export .PLY</span>
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
}
