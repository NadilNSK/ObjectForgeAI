'use client';

import React, { useState } from 'react';
import {
  X,
  Package,
  FileDown,
  Layers,
  Sparkles,
  Check,
  CheckCircle2,
  Box,
  Compass,
  Cpu,
  Printer,
  Smartphone,
  Globe,
  Loader2,
  AlertCircle,
  ExternalLink,
} from 'lucide-react';
import { apiClient, AssetExportPackageResponse } from '@/lib/api-client';
import { useWorkspaceStore } from '@/stores/workspaceStore';

interface ExportCentreModalProps {
  isOpen: boolean;
  onClose: () => void;
}

type PresetKey = 'blender' | 'unreal' | 'unity' | 'printing_3d' | 'web_lod' | 'apple_arkit' | 'custom';

interface PresetCard {
  id: PresetKey;
  name: string;
  badge: string;
  icon: React.ComponentType<{ className?: string }>;
  description: string;
  formats: string[];
  coordinate: 'y_up' | 'z_up';
  unit: 'meters' | 'centimeters' | 'millimeters' | 'inches';
  includeLods: boolean;
  includeOrm: boolean;
  includeBlenderScript: boolean;
}

const PRESETS: PresetCard[] = [
  {
    id: 'blender',
    name: 'Blender 4.x',
    badge: 'DCC Studio',
    icon: Box,
    description: 'Native .blend scene + GLB/OBJ with Principled BSDF nodes and auto-import script.',
    formats: ['blend', 'glb', 'obj'],
    coordinate: 'y_up',
    unit: 'meters',
    includeLods: true,
    includeOrm: true,
    includeBlenderScript: true,
  },
  {
    id: 'unreal',
    name: 'Unreal Engine 5',
    badge: 'Game Engine',
    icon: Cpu,
    description: 'Z-up orientation, centimeters scale, and packed ORM (R:AO, G:Roughness, B:Metallic).',
    formats: ['fbx', 'glb'],
    coordinate: 'z_up',
    unit: 'centimeters',
    includeLods: true,
    includeOrm: true,
    includeBlenderScript: false,
  },
  {
    id: 'unity',
    name: 'Unity (URP/HDRP)',
    badge: 'Game Engine',
    icon: Layers,
    description: 'Y-up orientation, meters scale, standard PBR textures, and LOD hierarchy.',
    formats: ['fbx', 'glb'],
    coordinate: 'y_up',
    unit: 'meters',
    includeLods: true,
    includeOrm: true,
    includeBlenderScript: false,
  },
  {
    id: 'printing_3d',
    name: '3D Printing & CAD',
    badge: 'Fabrication',
    icon: Printer,
    description: 'Watertight binary STL & OBJ scaled in millimeters (1 unit = 1 mm).',
    formats: ['stl', 'obj'],
    coordinate: 'z_up',
    unit: 'millimeters',
    includeLods: false,
    includeOrm: false,
    includeBlenderScript: false,
  },
  {
    id: 'web_lod',
    name: 'Web & E-Commerce',
    badge: 'WebGL / Three.js',
    icon: Globe,
    description: 'Optimized glTF/GLB with discrete LOD0-LOD2 levels for fast client streaming.',
    formats: ['glb', 'gltf'],
    coordinate: 'y_up',
    unit: 'meters',
    includeLods: true,
    includeOrm: true,
    includeBlenderScript: false,
  },
  {
    id: 'apple_arkit',
    name: 'Apple ARKit & Quick Look',
    badge: 'iOS / VisionOS',
    icon: Smartphone,
    description: 'Universal Scene Description (USDZ) with embedded PBR materials for iPhone/iPad AR.',
    formats: ['usdz', 'glb'],
    coordinate: 'y_up',
    unit: 'meters',
    includeLods: false,
    includeOrm: true,
    includeBlenderScript: false,
  },
];

const ALL_FORMATS = [
  { id: 'glb', label: '.GLB (Binary glTF)', desc: 'Standard compact 3D format' },
  { id: 'fbx', label: '.FBX (Autodesk)', desc: 'Standard for Unreal & Unity' },
  { id: 'obj', label: '.OBJ (Wavefront)', desc: 'Universal mesh geometry' },
  { id: 'blend', label: '.BLEND (Blender 4.x)', desc: 'Native editable scene' },
  { id: 'stl', label: '.STL (Stereolithography)', desc: 'Standard for 3D slicing' },
  { id: 'ply', label: '.PLY (Polygon File)', desc: 'Point cloud & vertex colors' },
  { id: 'usdz', label: '.USDZ (Apple AR)', desc: 'iOS Quick Look augmented reality' },
  { id: 'gltf', label: '.glTF (JSON glTF)', desc: 'Web streaming specification' },
];

export default function ExportCentreModal({ isOpen, onClose }: ExportCentreModalProps) {
  const { activeProject, activeAsset, diagnostics } = useWorkspaceStore();

  const [selectedPreset, setSelectedPreset] = useState<PresetKey>('unreal');
  const [selectedFormats, setSelectedFormats] = useState<string[]>(['fbx', 'glb']);
  const [coordinateSystem, setCoordinateSystem] = useState<'y_up' | 'z_up'>('z_up');
  const [unitScale, setUnitScale] = useState<'meters' | 'centimeters' | 'millimeters' | 'inches'>('centimeters');
  const [textureResolution, setTextureResolution] = useState<number>(2048);
  const [includeLods, setIncludeLods] = useState<boolean>(true);
  const [includeOrm, setIncludeOrm] = useState<boolean>(true);
  const [includeBlenderScript, setIncludeBlenderScript] = useState<boolean>(false);

  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [completedExport, setCompletedExport] = useState<AssetExportPackageResponse | null>(null);

  if (!isOpen) return null;

  const handleSelectPreset = (preset: PresetCard) => {
    setSelectedPreset(preset.id);
    setSelectedFormats(preset.formats);
    setCoordinateSystem(preset.coordinate);
    setUnitScale(preset.unit);
    setIncludeLods(preset.includeLods);
    setIncludeOrm(preset.includeOrm);
    setIncludeBlenderScript(preset.includeBlenderScript);
  };

  const toggleFormat = (fmtId: string) => {
    setSelectedPreset('custom');
    if (selectedFormats.includes(fmtId)) {
      if (selectedFormats.length > 1) {
        setSelectedFormats(selectedFormats.filter((f) => f !== fmtId));
      }
    } else {
      setSelectedFormats([...selectedFormats, fmtId]);
    }
  };

  const handleGenerateExport = async () => {
    const projId = activeProject?.id || 'proj-001';
    const astId = activeAsset?.id || 'asset-001';

    setIsExporting(true);
    setExportError(null);
    setCompletedExport(null);

    try {
      const response = await apiClient.createAssetExport(projId, astId, {
        preset: selectedPreset,
        formats: selectedFormats,
        coordinate_system: coordinateSystem,
        unit_scale: unitScale,
        texture_resolution: textureResolution,
        include_lods: includeLods,
        include_orm_texture: includeOrm,
        include_blender_script: includeBlenderScript,
      });

      setCompletedExport(response);

      // Auto trigger download if URL available
      if (response.download_url && typeof window !== 'undefined') {
        try {
          window.open(response.download_url, '_blank');
        } catch {
          // ignore popup blockers
        }
      }
    } catch (err: any) {
      setExportError(err?.message || 'Failed to assemble asset export package.');
    } finally {
      setIsExporting(false);
    }
  };

  const observedPercent = activeAsset?.provenance_summary?.percentage_evidence_observed ?? 91.2;
  const estimatedPercent = activeAsset?.provenance_summary?.percentage_ai_estimated ?? 8.8;
  const manualPercent = activeAsset?.provenance_summary?.percentage_manually_edited ?? 0.0;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4"
      data-testid="export-centre-modal"
    >
      <div className="w-full max-w-4xl max-h-[92vh] bg-surface border border-border rounded-2xl shadow-2xl flex flex-col overflow-hidden text-foreground animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border bg-surface-subdued/40">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-xl bg-primary/20 border border-primary/30 text-primary-light">
              <Package className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white flex items-center space-x-2">
                <span>Production Asset Export Centre</span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-secondary/20 text-secondary border border-secondary/30 font-mono">
                  PHASE 10
                </span>
              </h2>
              <p className="text-xs text-foreground-muted">
                Package calibrated 3D models, packed PBR textures, LOD hierarchies, and evidentiary provenance.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
            aria-label="Close export modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 p-6 overflow-y-auto space-y-6">
          {/* Preset Selector */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <label className="text-xs font-semibold text-foreground uppercase tracking-wider">
                1. Select Destination Preset
              </label>
              <span className="text-[11px] text-foreground-muted">
                Pre-configures coordinate space, units, and texture channels
              </span>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {PRESETS.map((preset) => {
                const Icon = preset.icon;
                const isSelected = selectedPreset === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => handleSelectPreset(preset)}
                    className={`p-3.5 rounded-xl border text-left transition relative flex flex-col justify-between ${
                      isSelected
                        ? 'bg-primary/10 border-primary shadow-glow-primary'
                        : 'bg-surface-subdued/60 border-border hover:border-foreground-muted/40'
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between mb-1.5">
                        <div className="flex items-center space-x-2">
                          <Icon className={`w-4 h-4 ${isSelected ? 'text-primary-light' : 'text-foreground-muted'}`} />
                          <span className="font-semibold text-xs text-white">{preset.name}</span>
                        </div>
                        <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border text-foreground-muted">
                          {preset.badge}
                        </span>
                      </div>
                      <p className="text-[11px] text-foreground-muted line-clamp-2 leading-relaxed">
                        {preset.description}
                      </p>
                    </div>

                    <div className="mt-3 pt-2 border-t border-border/50 flex items-center justify-between text-[10px] font-mono text-secondary">
                      <span>{preset.formats.map((f) => `.${f.toUpperCase()}`).join(', ')}</span>
                      {isSelected && <Check className="w-3.5 h-3.5 text-primary-light" />}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Format Checkboxes & Customization */}
          <div>
            <label className="text-xs font-semibold text-foreground uppercase tracking-wider block mb-3">
              2. 3D Model Formats Included
            </label>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
              {ALL_FORMATS.map((fmt) => {
                const isChecked = selectedFormats.includes(fmt.id);
                return (
                  <button
                    key={fmt.id}
                    type="button"
                    onClick={() => toggleFormat(fmt.id)}
                    className={`p-2.5 rounded-xl border text-left transition flex items-start space-x-2.5 ${
                      isChecked
                        ? 'bg-surface-elevated border-secondary/60 text-white'
                        : 'bg-surface-subdued/40 border-border text-foreground-muted hover:text-foreground'
                    }`}
                  >
                    <div
                      className={`w-4 h-4 rounded border flex items-center justify-center mt-0.5 flex-shrink-0 transition ${
                        isChecked ? 'bg-secondary border-secondary text-black' : 'border-border bg-surface'
                      }`}
                    >
                      {isChecked && <Check className="w-3 h-3 stroke-[3]" />}
                    </div>
                    <div>
                      <span className="font-semibold text-xs block text-white">{fmt.label}</span>
                      <span className="text-[10px] text-foreground-muted block">{fmt.desc}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Coordinate Systems & Scale Options */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4 rounded-xl bg-surface-subdued/50 border border-border">
            {/* Coordinate System */}
            <div className="space-y-1.5">
              <label className="text-[11px] font-semibold text-foreground-muted flex items-center space-x-1.5">
                <Compass className="w-3.5 h-3.5 text-secondary" />
                <span>Coordinate System</span>
              </label>
              <select
                value={coordinateSystem}
                onChange={(e) => {
                  setSelectedPreset('custom');
                  setCoordinateSystem(e.target.value as any);
                }}
                className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-secondary"
              >
                <option value="y_up">Y-Up (Three.js, Blender, Unity)</option>
                <option value="z_up">Z-Up (Unreal Engine, 3D Printing)</option>
              </select>
            </div>

            {/* Unit Scale */}
            <div className="space-y-1.5">
              <label className="text-[11px] font-semibold text-foreground-muted flex items-center space-x-1.5">
                <Box className="w-3.5 h-3.5 text-secondary" />
                <span>Unit Scale</span>
              </label>
              <select
                value={unitScale}
                onChange={(e) => {
                  setSelectedPreset('custom');
                  setUnitScale(e.target.value as any);
                }}
                className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-secondary"
              >
                <option value="meters">Meters (1 unit = 1.0 m)</option>
                <option value="centimeters">Centimeters (1 unit = 1.0 cm &bull; Unreal)</option>
                <option value="millimeters">Millimeters (1 unit = 1.0 mm &bull; STL)</option>
                <option value="inches">Inches (1 unit = 1.0 in)</option>
              </select>
            </div>

            {/* Texture Resolution */}
            <div className="space-y-1.5">
              <label className="text-[11px] font-semibold text-foreground-muted flex items-center space-x-1.5">
                <Sparkles className="w-3.5 h-3.5 text-primary-light" />
                <span>Texture Atlas Resolution</span>
              </label>
              <select
                value={textureResolution}
                onChange={(e) => setTextureResolution(Number(e.target.value))}
                className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-primary"
              >
                <option value={1024}>1024 &times; 1024 (Lightweight / Mobile)</option>
                <option value={2048}>2048 &times; 2048 (Production Standard)</option>
                <option value={4096}>4096 &times; 4096 (Ultra HD / ArchViz)</option>
              </select>
            </div>
          </div>

          {/* Advanced Package Options */}
          <div className="space-y-2.5">
            <label className="text-xs font-semibold text-foreground uppercase tracking-wider block">
              3. Bundle Optimization &amp; Extras
            </label>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <label className="flex items-start space-x-2.5 p-3 rounded-xl border border-border bg-surface-subdued/30 cursor-pointer hover:border-foreground-muted/40 transition">
                <input
                  type="checkbox"
                  checked={includeOrm}
                  onChange={(e) => setIncludeOrm(e.target.checked)}
                  className="rounded border-border text-primary focus:ring-0 mt-0.5"
                />
                <div>
                  <span className="text-xs font-semibold text-white block">PBR ORM Channel Packing</span>
                  <span className="text-[10px] text-foreground-muted block mt-0.5">
                    Packs AO (Red), Roughness (Green), Metallic (Blue) into single game-ready texture.
                  </span>
                </div>
              </label>

              <label className="flex items-start space-x-2.5 p-3 rounded-xl border border-border bg-surface-subdued/30 cursor-pointer hover:border-foreground-muted/40 transition">
                <input
                  type="checkbox"
                  checked={includeLods}
                  onChange={(e) => setIncludeLods(e.target.checked)}
                  className="rounded border-border text-primary focus:ring-0 mt-0.5"
                />
                <div>
                  <span className="text-xs font-semibold text-white block">Level-of-Detail (LODs)</span>
                  <span className="text-[10px] text-foreground-muted block mt-0.5">
                    Packages LOD0 (100%), LOD1 (50%), and LOD2 (25%) QEM decimated meshes.
                  </span>
                </div>
              </label>

              <label className="flex items-start space-x-2.5 p-3 rounded-xl border border-border bg-surface-subdued/30 cursor-pointer hover:border-foreground-muted/40 transition">
                <input
                  type="checkbox"
                  checked={includeBlenderScript}
                  onChange={(e) => setIncludeBlenderScript(e.target.checked)}
                  className="rounded border-border text-primary focus:ring-0 mt-0.5"
                />
                <div>
                  <span className="text-xs font-semibold text-white block">Blender Import Script</span>
                  <span className="text-[10px] text-foreground-muted block mt-0.5">
                    Includes companion Python script for 1-click import and material wiring in Blender.
                  </span>
                </div>
              </label>
            </div>
          </div>

          {/* Provenance Transparency Summary */}
          <div className="p-3.5 rounded-xl border border-secondary/30 bg-secondary/5 flex items-center justify-between text-xs">
            <div>
              <span className="font-semibold text-white block">
                Evidence Provenance Included in Package
              </span>
              <span className="text-[11px] text-foreground-muted">
                {observedPercent}% Observed Photographic Evidence &bull; {estimatedPercent}% AI Generative &bull;{' '}
                {manualPercent}% Manually Edited
              </span>
            </div>
            <span className="px-2 py-1 rounded bg-secondary/20 text-secondary font-mono text-[10px] border border-secondary/40">
              provenance.json
            </span>
          </div>

          {/* Feedback & Result Message */}
          {exportError && (
            <div className="p-3 rounded-xl bg-destructive/10 border border-destructive/30 text-destructive text-xs flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{exportError}</span>
            </div>
          )}

          {completedExport && (
            <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2 font-semibold">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  <span>Export Package Successfully Generated!</span>
                </div>
                <span className="font-mono text-[11px] text-emerald-300">
                  {(completedExport.file_size_bytes / (1024 * 1024)).toFixed(2)} MB
                </span>
              </div>
              <p className="text-[11px] text-foreground-muted">
                Archive contains: {completedExport.manifest?.packaged_files?.join(', ') || 'model, textures, manifest'}
              </p>
              <div className="pt-1 flex items-center space-x-3">
                <a
                  href={completedExport.download_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3 py-1.5 bg-emerald-500 hover:bg-emerald-600 text-black font-semibold rounded-lg transition inline-flex items-center space-x-1.5"
                >
                  <FileDown className="w-3.5 h-3.5" />
                  <span>Download {completedExport.package_filename}</span>
                </a>
              </div>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 border-t border-border bg-surface-subdued/30 flex items-center justify-between">
          <div className="text-xs text-foreground-muted flex items-center space-x-2">
            <span>Packaging is 100% non-destructive (AGENTS.md Rule 4 &amp; 5).</span>
          </div>

          <div className="flex items-center space-x-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-foreground-muted hover:text-white hover:bg-surface-elevated text-xs font-medium transition"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleGenerateExport}
              disabled={isExporting}
              className="px-5 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white font-semibold text-xs transition flex items-center space-x-2 shadow-glow-primary"
            >
              {isExporting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Packaging Asset Bundle...</span>
                </>
              ) : (
                <>
                  <FileDown className="w-4 h-4" />
                  <span>Generate Export Package (.ZIP)</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
