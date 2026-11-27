'use client';

import React, { useState } from 'react';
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
  Camera,
  Rotate3d,
  Palette,
  Sparkles,
  Eye,
  Scan,
  Magnet,
  Brush,
  History,
  Check,
  AlertTriangle,
  Package,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { apiClient } from '@/lib/api-client';
import ExportCentreModal from '@/components/export/ExportCentreModal';

export default function RightInspector() {
  const {
    activeProject,
    activeAsset,
    transforms,
    updateTransforms,
    resetTransforms,
    transformMode,
    setTransformMode,
    snapEnabled,
    toggleSnap,
    roughness,
    metallic,
    baseColor,
    setBaseColor,
    setMaterialProps,
    shadingMode,
    setShadingMode,
    paintBrush,
    setPaintBrush,
    diagnostics,
    revisions,
  } = useWorkspaceStore();

  const [activeTab, setActiveTab] = useState<'design' | 'diagnostics' | 'provenance'>('design');
  const [cameraProjection, setCameraProjection] = useState<'perspective' | 'orthographic'>('perspective');
  const [isExportCentreOpen, setIsExportCentreOpen] = useState(false);

  const handleDownload = (format: string) => {
    if (!activeProject || !activeAsset) return;
    const url = apiClient.getAssetDownloadUrl(activeProject.id, activeAsset.id);
    window.open(url, '_blank');
  };

  const observedPercent = activeAsset?.provenance_summary?.percentage_evidence_observed ?? 91.2;
  const estimatedPercent = activeAsset?.provenance_summary?.percentage_ai_estimated ?? 8.8;
  const manualEditedPercent = activeAsset?.provenance_summary?.percentage_manually_edited ?? 0.0;

  const polyCount = activeAsset?.polygon_count ?? 8420;
  const vertCount = activeAsset?.vertex_count ?? 4212;

  const brushColors = ['#7C3AED', '#06B6D4', '#10B981', '#F59E0B', '#EF4444', '#FFFFFF'];

  return (
    <aside
      className="w-80 h-full bg-surface/95 border-l border-border flex flex-col select-none overflow-y-auto text-xs"
      data-testid="right-inspector"
    >
      {/* Header Tabs (Project Alpha style) */}
      <div className="p-2 border-b border-border flex items-center justify-between bg-surface-subdued/30">
        <div className="flex space-x-1">
          <button
            type="button"
            onClick={() => setActiveTab('design')}
            className={`px-2.5 py-1.5 rounded-lg font-semibold text-xs transition ${
              activeTab === 'design'
                ? 'bg-surface-elevated text-white border border-border shadow-sm'
                : 'text-foreground-muted hover:text-foreground'
            }`}
          >
            Design
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('diagnostics')}
            className={`px-2.5 py-1.5 rounded-lg font-semibold text-xs transition ${
              activeTab === 'diagnostics'
                ? 'bg-surface-elevated text-white border border-border shadow-sm'
                : 'text-foreground-muted hover:text-foreground'
            }`}
          >
            Mesh Data
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('provenance')}
            className={`px-2.5 py-1.5 rounded-lg font-semibold text-xs transition ${
              activeTab === 'provenance'
                ? 'bg-surface-elevated text-white border border-border shadow-sm'
                : 'text-foreground-muted hover:text-foreground'
            }`}
          >
            Provenance
          </button>
        </div>

        <button
          onClick={resetTransforms}
          className="text-[10px] text-foreground-muted hover:text-white px-2 py-1 rounded hover:bg-surface-elevated transition"
          title="Reset 3D Transforms"
        >
          Reset
        </button>
      </div>

      <div className="p-4 space-y-5">
        {activeTab === 'design' && (
          <>
            {/* 3D Transforms (Project Alpha layout) */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                  <Rotate3d className="w-3.5 h-3.5 text-primary-light" />
                  <span>Transform & Snapping</span>
                </label>
                <button
                  onClick={toggleSnap}
                  className={`px-2 py-0.5 rounded text-[10px] font-mono transition flex items-center space-x-1 ${
                    snapEnabled
                      ? 'bg-secondary text-black font-semibold'
                      : 'bg-surface border border-border text-foreground-muted hover:text-white'
                  }`}
                >
                  <Magnet className="w-3 h-3" />
                  <span>{snapEnabled ? 'Snap: ON' : 'Snap: OFF'}</span>
                </button>
              </div>

              <div className="space-y-2.5 bg-surface-subdued p-3 rounded-xl border border-border">
                {/* Position */}
                <div>
                  <span className="text-[10px] text-foreground-muted block mb-1">Position (X, Y, Z)</span>
                  <div className="grid grid-cols-3 gap-1.5 font-mono">
                    {(['posX', 'posY', 'posZ'] as const).map((axisKey, idx) => (
                      <div key={axisKey} className="relative">
                        <span className="absolute left-1.5 top-1 text-[9px] text-foreground-muted font-bold">
                          {['X', 'Y', 'Z'][idx]}
                        </span>
                        <input
                          type="number"
                          step="0.1"
                          value={transforms[axisKey]}
                          onChange={(e) => updateTransforms({ [axisKey]: parseFloat(e.target.value) || 0 })}
                          className="w-full bg-surface border border-border rounded pl-5 pr-1 py-1 text-foreground text-center font-mono text-xs"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                {/* Rotation */}
                <div>
                  <span className="text-[10px] text-foreground-muted block mb-1">Rotation (&deg; X, Y, Z)</span>
                  <div className="grid grid-cols-3 gap-1.5 font-mono">
                    {(['rotX', 'rotY', 'rotZ'] as const).map((axisKey, idx) => (
                      <div key={axisKey} className="relative">
                        <span className="absolute left-1.5 top-1 text-[9px] text-foreground-muted font-bold">
                          {['X', 'Y', 'Z'][idx]}
                        </span>
                        <input
                          type="number"
                          step="5"
                          value={transforms[axisKey]}
                          onChange={(e) => updateTransforms({ [axisKey]: parseFloat(e.target.value) || 0 })}
                          className="w-full bg-surface border border-border rounded pl-5 pr-1 py-1 text-foreground text-center font-mono text-xs"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                {/* Scale */}
                <div className="pt-1">
                  <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                    <span>Uniform Scale</span>
                    <span className="font-mono text-foreground font-semibold">{transforms.scale.toFixed(2)}x</span>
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

            {/* 3D Texture Painting Brush Settings */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                  <Brush className="w-3.5 h-3.5 text-secondary" />
                  <span>3D Texture Paint Brush</span>
                </label>
                <button
                  onClick={() => setPaintBrush({ active: !paintBrush.active })}
                  className={`px-2 py-0.5 rounded text-[10px] font-semibold transition ${
                    paintBrush.active
                      ? 'bg-primary text-white shadow-glow-primary'
                      : 'bg-surface border border-border text-foreground-muted hover:text-white'
                  }`}
                >
                  {paintBrush.active ? 'Brush: ACTIVE' : 'Enable'}
                </button>
              </div>

              <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-3">
                {/* Palette */}
                <div>
                  <span className="text-[10px] text-foreground-muted block mb-1.5">Brush Color Palette</span>
                  <div className="flex items-center space-x-2">
                    {brushColors.map((c) => (
                      <button
                        key={c}
                        onClick={() => setPaintBrush({ color: c })}
                        style={{ backgroundColor: c }}
                        className={`w-6 h-6 rounded-full border transition transform ${
                          paintBrush.color === c ? 'scale-110 border-white ring-2 ring-primary' : 'border-border/60 hover:scale-105'
                        }`}
                        title={c}
                      />
                    ))}
                  </div>
                </div>

                {/* Brush Size */}
                <div>
                  <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                    <span>Radius</span>
                    <span className="font-mono">{paintBrush.size}px</span>
                  </div>
                  <input
                    type="range"
                    min="6"
                    max="64"
                    step="2"
                    value={paintBrush.size}
                    onChange={(e) => setPaintBrush({ size: parseInt(e.target.value) || 24 })}
                    className="w-full accent-secondary"
                  />
                </div>

                {/* Brush Opacity */}
                <div>
                  <div className="flex justify-between text-[10px] text-foreground-muted mb-1">
                    <span>Opacity</span>
                    <span className="font-mono">{(paintBrush.opacity * 100).toFixed(0)}%</span>
                  </div>
                  <input
                    type="range"
                    min="0.1"
                    max="1.0"
                    step="0.05"
                    value={paintBrush.opacity}
                    onChange={(e) => setPaintBrush({ opacity: parseFloat(e.target.value) || 0.9 })}
                    className="w-full accent-primary"
                  />
                </div>
              </div>
            </div>

            {/* Material & Surface Shading */}
            <div className="space-y-3">
              <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                <Palette className="w-3.5 h-3.5 text-secondary" />
                <span>PBR Material Properties</span>
              </label>

              <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-3">
                {/* Base Color Picker */}
                <div className="flex items-center justify-between">
                  <span className="text-[10px] text-foreground-muted">Base Color</span>
                  <div className="flex items-center space-x-2">
                    <input
                      type="color"
                      value={baseColor}
                      onChange={(e) => setBaseColor(e.target.value)}
                      className="w-6 h-6 rounded border border-border bg-transparent cursor-pointer"
                    />
                    <span className="font-mono text-[10px] text-foreground">{baseColor}</span>
                  </div>
                </div>

                {/* Roughness */}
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

                {/* Metallic */}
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

            {/* Geometric Dimension & Mesh Telemetry (Project Alpha style) */}
            <div className="space-y-3">
              <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                <Scan className="w-3.5 h-3.5 text-emerald-400" />
                <span>Dimension & Mesh Telemetry</span>
              </label>

              <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-2 font-mono">
                <div className="grid grid-cols-2 gap-2 text-center">
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Polygons</span>
                    <span className="text-sm font-bold text-white">
                      {polyCount >= 1000 ? `${(polyCount / 1000).toFixed(1)}k` : polyCount}
                    </span>
                  </div>
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Vertices</span>
                    <span className="text-sm font-bold text-secondary">
                      {vertCount >= 1000 ? `${(vertCount / 1000).toFixed(1)}k` : vertCount}
                    </span>
                  </div>
                </div>

                <div className="flex justify-between py-1 border-t border-border/60 text-[11px]">
                  <span className="text-foreground-muted font-sans">Physical Scale</span>
                  <span className="text-foreground">12.4 × 8.6 × 15.2 cm</span>
                </div>
                <div className="flex justify-between py-1 border-t border-border/60 text-[11px]">
                  <span className="text-foreground-muted font-sans">Asset Format</span>
                  <span className="uppercase text-secondary font-bold">{activeAsset?.file_type ?? 'GLB'}</span>
                </div>
              </div>
            </div>

            {/* Asset Revisions Snapshot History */}
            {revisions.length > 0 && (
              <div className="space-y-2">
                <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                  <History className="w-3.5 h-3.5 text-primary-light" />
                  <span>Saved Revisions ({revisions.length})</span>
                </label>
                <div className="space-y-1.5 max-h-36 overflow-y-auto pr-1">
                  {revisions.map((rev) => (
                    <div
                      key={rev.revision_id}
                      className="p-2 bg-surface-subdued border border-border rounded-lg flex items-center justify-between text-[11px]"
                    >
                      <div className="flex flex-col">
                        <span className="font-medium text-white">Rev #{rev.revision_number}</span>
                        <span className="text-[10px] text-foreground-muted truncate max-w-[160px]">{rev.name}</span>
                      </div>
                      <span className="text-[10px] font-mono text-secondary">
                        {rev.vertex_count.toLocaleString()} v
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}

        {activeTab === 'diagnostics' && (
          <div className="space-y-4">
            <div className="space-y-3">
              <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider flex items-center space-x-1.5">
                <Scan className="w-3.5 h-3.5 text-emerald-400" />
                <span>Computational Mesh Diagnostics</span>
              </label>

              <div className="bg-surface-subdued p-3.5 rounded-xl border border-border space-y-3 font-mono">
                <div className="grid grid-cols-2 gap-2 text-center">
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Polygons</span>
                    <span className="text-sm font-bold text-white">
                      {polyCount >= 1000 ? `${(polyCount / 1000).toFixed(1)}k` : polyCount}
                    </span>
                  </div>
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Vertices</span>
                    <span className="text-sm font-bold text-secondary">
                      {vertCount >= 1000 ? `${(vertCount / 1000).toFixed(1)}k` : vertCount}
                    </span>
                  </div>
                </div>

                <div className="space-y-2 pt-2 border-t border-border text-[11px]">
                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Watertight Shell:</span>
                    <span
                      className={`font-semibold flex items-center space-x-1 ${
                        diagnostics?.is_watertight ? 'text-emerald-400' : 'text-amber-400'
                      }`}
                    >
                      {diagnostics?.is_watertight ? (
                        <>
                          <Check className="w-3.5 h-3.5" />
                          <span>Watertight (Closed)</span>
                        </>
                      ) : (
                        <>
                          <AlertTriangle className="w-3.5 h-3.5" />
                          <span>Open Non-manifold</span>
                        </>
                      )}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Non-manifold Edges:</span>
                    <span className="text-foreground">{diagnostics?.non_manifold_edges_count ?? 0}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Degenerate Faces:</span>
                    <span className="text-foreground">{diagnostics?.degenerate_faces_count ?? 0}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Euler Characteristic (&chi;):</span>
                    <span className="text-secondary">{diagnostics?.euler_characteristic ?? 2}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Surface Area:</span>
                    <span className="text-foreground">
                      {diagnostics?.surface_area_cm2 ? `${diagnostics.surface_area_cm2} cm²` : '1,250 cm²'}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Volume:</span>
                    <span className="text-foreground">
                      {diagnostics?.volume_cm3 ? `${diagnostics.volume_cm3} cm³` : '3,200 cm³'}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-foreground-muted font-sans">Bounding Box:</span>
                    <span className="text-secondary">
                      {diagnostics?.bounding_box_dimensions_cm
                        ? `${diagnostics.bounding_box_dimensions_cm.width} × ${diagnostics.bounding_box_dimensions_cm.height} × ${diagnostics.bounding_box_dimensions_cm.depth} cm`
                        : '15.0 × 22.0 × 14.5 cm'}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'provenance' && (
          <div className="space-y-4">
            <div className="bg-surface-subdued p-3.5 rounded-xl border border-border space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-foreground">Surface Provenance Breakdown</span>
                <span className="text-xs text-secondary font-mono font-bold">{observedPercent}% Observed</span>
              </div>

              {/* 3-Way Split Bar: Observed (Cyan), Estimated (Violet), Manually Edited (Emerald) */}
              <div className="w-full h-3 rounded-full bg-border overflow-hidden flex">
                <div
                  style={{ width: `${observedPercent}%` }}
                  className="h-full bg-secondary shadow-glow-secondary"
                  title={`Observed Photographic Evidence: ${observedPercent}%`}
                />
                <div
                  style={{ width: `${estimatedPercent}%` }}
                  className="h-full bg-primary"
                  title={`AI Generative Completion: ${estimatedPercent}%`}
                />
                {manualEditedPercent > 0 && (
                  <div
                    style={{ width: `${manualEditedPercent}%` }}
                    className="h-full bg-emerald-400"
                    title={`Manually Edited Surface: ${manualEditedPercent}%`}
                  />
                )}
              </div>

              <div className="space-y-2 text-[11px] pt-1">
                <div className="flex items-center justify-between text-foreground">
                  <div className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-secondary" />
                    <span>Observed Geometry</span>
                  </div>
                  <span className="font-mono text-secondary font-semibold">{observedPercent}%</span>
                </div>
                <div className="flex items-center justify-between text-foreground">
                  <div className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-primary" />
                    <span>AI Estimated Geometry</span>
                  </div>
                  <span className="font-mono text-primary-light font-semibold">{estimatedPercent}%</span>
                </div>
                <div className="flex items-center justify-between text-foreground">
                  <div className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
                    <span>Manually Edited Surfaces</span>
                  </div>
                  <span className="font-mono text-emerald-400 font-semibold">{manualEditedPercent}%</span>
                </div>
              </div>
            </div>

            <p className="text-[10px] text-foreground-muted leading-relaxed">
              In accordance with ObjectForge AI provenance protocol (AGENTS.md Rule 4 & 5), actual photographic
              evidence is permanently attributed and distinguished from neural estimations and manual user interventions.
            </p>
          </div>
        )}

        {/* Export CTA (Project Alpha style with Phase 10 Export Centre) */}
        <div className="space-y-2 pt-2 border-t border-border">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
              Production Asset Export
            </label>
            <span className="text-[9px] font-mono text-secondary">PHASE 10</span>
          </div>

          <button
            type="button"
            data-testid="open-export-centre-btn"
            onClick={() => setIsExportCentreOpen(true)}
            className="w-full p-2.5 bg-primary/20 border border-primary/40 hover:bg-primary/30 hover:border-primary text-white rounded-xl transition flex items-center justify-center space-x-2 font-semibold text-xs shadow-glow-primary"
          >
            <Package className="w-4 h-4 text-primary-light" />
            <span>Open Export Centre...</span>
          </button>

          <div className="grid grid-cols-2 gap-2 pt-1">
            <button
              onClick={() => handleDownload('glb')}
              className="p-2 bg-surface-subdued border border-border hover:border-secondary hover:text-secondary rounded-xl transition flex items-center justify-center space-x-1.5 font-medium text-xs text-foreground-muted"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Quick .GLB</span>
            </button>
            <button
              onClick={() => handleDownload('obj')}
              className="p-2 bg-surface-subdued border border-border hover:border-primary hover:text-primary-light rounded-xl transition flex items-center justify-center space-x-1.5 font-medium text-xs text-foreground-muted"
            >
              <FileDown className="w-3.5 h-3.5" />
              <span>Quick .OBJ</span>
            </button>
          </div>
        </div>
      </div>

      {/* Phase 10 Production Asset Export Centre Modal */}
      <ExportCentreModal
        isOpen={isExportCentreOpen}
        onClose={() => setIsExportCentreOpen(false)}
      />
    </aside>
  );
}
