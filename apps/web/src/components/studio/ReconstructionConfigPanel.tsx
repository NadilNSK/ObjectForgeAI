'use client';

import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Cpu,
  Layers,
  Camera,
  Video,
  Sliders,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  ShieldCheck,
  CheckCircle2,
  Clock,
  Play,
  RotateCw,
  Zap,
  Info,
} from 'lucide-react';
import { apiClient, EvidenceItem, ReconstructionJob } from '@/lib/api-client';

interface ReconstructionConfigPanelProps {
  projectId: string;
  evidenceList: EvidenceItem[];
  onJobSubmitted?: (job: ReconstructionJob) => void;
}

export type EngineMode = 'single_image' | 'photogrammetry' | 'video' | 'hybrid';
export type QualityProfile = 'fast' | 'balanced' | 'high' | 'ultra';

export default function ReconstructionConfigPanel({
  projectId,
  evidenceList,
  onJobSubmitted,
}: ReconstructionConfigPanelProps) {
  // Engine Mode & Quality Profile
  const [engineMode, setEngineMode] = useState<EngineMode>('photogrammetry');
  const [qualityProfile, setQualityProfile] = useState<QualityProfile>('balanced');
  const [targetCategory, setTargetCategory] = useState<'mechanical' | 'ceramic' | 'organic' | 'thin'>('ceramic');

  // Advanced Overrides Accordion
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [featureMatcher, setFeatureMatcher] = useState<'SIFT' | 'ORB'>('SIFT');
  const [denseMesher, setDenseMesher] = useState<'Poisson' | 'Delaunay'>('Poisson');
  const [topologyRepair, setTopologyRepair] = useState(true);
  const [holeFillingRadius, setHoleFillingRadius] = useState(15);
  const [uvResolution, setUvResolution] = useState<'1024' | '2048' | '4096'>('2048');
  const [pbrEstimation, setPbrEstimation] = useState(true);

  // Hybrid Consent
  const [consentHybrid, setConsentHybrid] = useState(false);

  // Hardware Telemetry & Estimates
  const [hardwareInfo, setHardwareInfo] = useState<{
    compute_device: string;
    cuda_available: boolean;
    vram_mb: number;
    cpu_cores: number;
    ram_gb: number;
  } | null>(null);

  const [estimate, setEstimate] = useState<{
    estimated_seconds: number;
    estimated_vram_gb: number;
    recommended_hardware: string;
    hardware_warning?: string;
  } | null>(null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Fetch Hardware Capabilities
  useEffect(() => {
    apiClient
      .getProfiles()
      .then((data: any) => {
        setHardwareInfo({
          compute_device: data.compute_device || 'cpu',
          cuda_available: Boolean(data.cuda_available),
          vram_mb: Number(data.vram_mb || 0),
          cpu_cores: Number(data.cpu_cores || 4),
          ram_gb: Number(data.ram_gb || 8),
        });
      })
      .catch(() => {
        // Fallback safe telemetry
        setHardwareInfo({
          compute_device: 'cpu',
          cuda_available: false,
          vram_mb: 0,
          cpu_cores: 4,
          ram_gb: 8,
        });
      });
  }, []);

  // Update Estimate
  useEffect(() => {
    if (!projectId) return;
    const evidenceIds = evidenceList.map((e) => e.id);
    apiClient
      .estimateJob(projectId, {
        engine_mode: engineMode,
        quality_profile: qualityProfile,
        evidence_ids: evidenceIds,
      })
      .then((res: any) => {
        setEstimate({
          estimated_seconds: res.estimated_seconds || res.estimated_duration_seconds || 45,
          estimated_vram_gb: res.estimated_vram_gb || 0,
          recommended_hardware: res.recommended_hardware || 'Multi-Core CPU',
          hardware_warning: res.hardware_warning,
        });
      })
      .catch(() => {
        setEstimate({
          estimated_seconds: 45,
          estimated_vram_gb: 0,
          recommended_hardware: 'Multi-Core CPU',
        });
      });
  }, [projectId, engineMode, qualityProfile, evidenceList.length]);

  // Handle Form Submit
  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;

    if (engineMode === 'hybrid' && !consentHybrid) {
      setError('Hybrid AI reconstruction requires explicit user consent for approximate geometry completion.');
      return;
    }

    setIsSubmitting(true);
    setError(null);
    setSuccessMessage(null);

    const advancedParams = {
      feature_matcher: featureMatcher,
      dense_mesher: denseMesher,
      topology_repair: topologyRepair,
      hole_filling_radius_mm: holeFillingRadius,
      uv_resolution: uvResolution,
      pbr_estimation: pbrEstimation,
      target_category: targetCategory,
    };

    try {
      const job = await apiClient.submitJob(projectId, {
        engine_mode: engineMode,
        quality_profile: qualityProfile,
        evidence_ids: evidenceList.map((e) => e.id),
        consent_approximate_completion: consentHybrid,
        parameters: advancedParams,
      });

      setSuccessMessage(`Job dispatched! Stage: ${job.current_stage || 'queued'}`);
      if (onJobSubmitted) {
        onJobSubmitted(job);
      }
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err: any) {
      setError(err.message || 'Failed to dispatch reconstruction job');
    } finally {
      setIsSubmitting(false);
    }
  };

  const isLowVram = hardwareInfo && hardwareInfo.cuda_available && hardwareInfo.vram_mb <= 4096;

  return (
    <div className="space-y-5 text-xs text-foreground select-none" data-testid="reconstruction-config-panel">
      {/* Hardware Telemetry Strip (NeuroFox style) */}
      <div className="bg-surface-elevated/80 border border-border rounded-xl p-3 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Cpu className="w-4 h-4 text-secondary" />
          <div>
            <span className="font-semibold text-foreground text-[11px] block">
              {hardwareInfo?.cuda_available
                ? `CUDA GPU (${Math.round(hardwareInfo.vram_mb / 1024)} GB VRAM)`
                : 'CPU Compute Engine'}
            </span>
            <span className="text-[10px] text-foreground-muted">
              {hardwareInfo?.cpu_cores} Cores • {hardwareInfo?.ram_gb} GB RAM
            </span>
          </div>
        </div>
        <span
          className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold ${
            hardwareInfo?.cuda_available
              ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
              : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
          }`}
        >
          {hardwareInfo?.cuda_available ? 'ACCELERATED' : 'CPU FALLBACK'}
        </span>
      </div>

      {/* Low VRAM Warning Banner (Constraint Rule 6) */}
      {isLowVram && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3 flex items-start space-x-2.5 text-amber-300">
          <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5 text-amber-400" />
          <div className="text-[11px] leading-tight space-y-1">
            <span className="font-semibold block">Consumer Low-VRAM Safeguard Active</span>
            <p className="text-amber-200/80">
              GPU has {Math.round(hardwareInfo?.vram_mb || 0)} MB VRAM. Processing will run in chunked batches with
              automatic CPU memory fallback.
            </p>
          </div>
        </div>
      )}

      {/* Mode Selector (Project Alpha & Resfort Style) */}
      <div className="space-y-2">
        <div className="flex justify-between items-center">
          <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider">
            Reconstruction Engine Mode
          </label>
          <span className="text-[10px] text-secondary font-mono">
            {engineMode === 'photogrammetry'
              ? 'SfM + Dense MVS'
              : engineMode === 'hybrid'
              ? 'Multi-View + AI Prior'
              : engineMode === 'video'
              ? 'Keyframe Decimation'
              : 'Neural Single Image'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2">
          {/* Photogrammetry */}
          <button
            type="button"
            onClick={() => setEngineMode('photogrammetry')}
            className={`p-2.5 rounded-xl border text-left transition flex flex-col justify-between ${
              engineMode === 'photogrammetry'
                ? 'bg-primary/15 border-primary text-white shadow-sm shadow-primary/20'
                : 'bg-surface border-border text-foreground-muted hover:border-border-active hover:text-foreground'
            }`}
          >
            <div className="flex items-center space-x-1.5 mb-1">
              <Camera className="w-3.5 h-3.5 text-secondary" />
              <span className="font-semibold text-xs text-foreground">Photogrammetry</span>
            </div>
            <p className="text-[10px] text-foreground-muted line-clamp-2">
              Multi-view dense scan with observed physical surfaces.
            </p>
          </button>

          {/* Hybrid AI */}
          <button
            type="button"
            onClick={() => setEngineMode('hybrid')}
            className={`p-2.5 rounded-xl border text-left transition flex flex-col justify-between ${
              engineMode === 'hybrid'
                ? 'bg-primary/15 border-primary text-white shadow-sm shadow-primary/20'
                : 'bg-surface border-border text-foreground-muted hover:border-border-active hover:text-foreground'
            }`}
          >
            <div className="flex items-center space-x-1.5 mb-1">
              <Sparkles className="w-3.5 h-3.5 text-primary-light" />
              <span className="font-semibold text-xs text-foreground">Hybrid AI</span>
            </div>
            <p className="text-[10px] text-foreground-muted line-clamp-2">
              Photogrammetry base with generative completion for missing views.
            </p>
          </button>

          {/* Video to 3D */}
          <button
            type="button"
            onClick={() => setEngineMode('video')}
            className={`p-2.5 rounded-xl border text-left transition flex flex-col justify-between ${
              engineMode === 'video'
                ? 'bg-primary/15 border-primary text-white shadow-sm shadow-primary/20'
                : 'bg-surface border-border text-foreground-muted hover:border-border-active hover:text-foreground'
            }`}
          >
            <div className="flex items-center space-x-1.5 mb-1">
              <Video className="w-3.5 h-3.5 text-emerald-400" />
              <span className="font-semibold text-xs text-foreground">Video to 3D</span>
            </div>
            <p className="text-[10px] text-foreground-muted line-clamp-2">
              Continuous 360 sweep frame tracking and parallax reconstruction.
            </p>
          </button>

          {/* Single Image */}
          <button
            type="button"
            onClick={() => setEngineMode('single_image')}
            className={`p-2.5 rounded-xl border text-left transition flex flex-col justify-between ${
              engineMode === 'single_image'
                ? 'bg-primary/15 border-primary text-white shadow-sm shadow-primary/20'
                : 'bg-surface border-border text-foreground-muted hover:border-border-active hover:text-foreground'
            }`}
          >
            <div className="flex items-center space-x-1.5 mb-1">
              <Zap className="w-3.5 h-3.5 text-amber-400" />
              <span className="font-semibold text-xs text-foreground">Single Image</span>
            </div>
            <p className="text-[10px] text-foreground-muted line-clamp-2">
              Fast feed-forward neural estimation from a single photo.
            </p>
          </button>
        </div>
      </div>

      {/* Target Category Cards (Resfort style) */}
      <div className="space-y-2">
        <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
          Physical Object Category Prior
        </label>
        <div className="grid grid-cols-4 gap-1.5 font-mono text-[10px]">
          {[
            { id: 'mechanical', label: 'Mechanical' },
            { id: 'ceramic', label: 'Ceramic' },
            { id: 'organic', label: 'Organic' },
            { id: 'thin', label: 'Thin/Holes' },
          ].map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setTargetCategory(cat.id as any)}
              className={`py-1.5 px-1 rounded-lg border text-center transition ${
                targetCategory === cat.id
                  ? 'bg-secondary/15 border-secondary text-secondary font-bold'
                  : 'bg-surface border-border text-foreground-muted hover:text-foreground'
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </div>

      {/* Quality Profile Slider / Buttons (NeuroFox style) */}
      <div className="space-y-2">
        <div className="flex justify-between items-center text-[11px]">
          <label className="font-semibold text-foreground-muted uppercase tracking-wider">
            Target Quality & Density
          </label>
          <span className="font-mono text-primary-light uppercase font-semibold">
            {qualityProfile} ({qualityProfile === 'fast' ? '50k' : qualityProfile === 'balanced' ? '150k' : qualityProfile === 'high' ? '300k' : '500k+'} faces)
          </span>
        </div>

        <div className="grid grid-cols-4 gap-1.5">
          {(['fast', 'balanced', 'high', 'ultra'] as QualityProfile[]).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setQualityProfile(p)}
              className={`py-2 rounded-xl border text-center font-mono text-[11px] transition ${
                qualityProfile === p
                  ? 'bg-primary text-white font-bold border-primary shadow-sm shadow-primary/30'
                  : 'bg-surface border-border text-foreground-muted hover:border-border-active hover:text-foreground'
              }`}
            >
              {p.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Mandatory Hybrid AI Consent Gate (AGENTS.md Rule 4 & Rule 10) */}
      {engineMode === 'hybrid' && (
        <div className="bg-primary/10 border border-primary/30 rounded-xl p-3.5 space-y-2">
          <div className="flex items-center space-x-2 text-primary-light font-semibold text-xs">
            <ShieldCheck className="w-4 h-4 text-primary" />
            <span>Hybrid Generative Geometry Consent</span>
          </div>
          <p className="text-[11px] text-foreground-muted leading-relaxed">
            In compliance with ObjectForge AI governance: Observed surfaces remain strictly photographic.
            Unobserved occluded geometry will be completed by generative neural priors.
          </p>
          <label className="flex items-start space-x-2.5 pt-1 cursor-pointer">
            <input
              type="checkbox"
              checked={consentHybrid}
              onChange={(e) => setConsentHybrid(e.target.checked)}
              className="mt-0.5 rounded border-border accent-primary"
            />
            <span className="text-[11px] text-foreground font-medium">
              I consent to approximate AI geometry completion for unobserved surfaces.
            </span>
          </label>
        </div>
      )}

      {/* Advanced Parameters Accordion (NeuroFox style) */}
      <div className="border border-border rounded-xl bg-surface/80 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="w-full p-3 flex items-center justify-between text-left hover:bg-surface-elevated transition"
        >
          <span className="font-semibold text-xs flex items-center space-x-2 text-foreground">
            <Sliders className="w-3.5 h-3.5 text-secondary" />
            <span>Advanced Reconstruction Parameters</span>
          </span>
          {showAdvanced ? (
            <ChevronUp className="w-4 h-4 text-foreground-muted" />
          ) : (
            <ChevronDown className="w-4 h-4 text-foreground-muted" />
          )}
        </button>

        {showAdvanced && (
          <div className="p-3.5 border-t border-border space-y-3 bg-surface-subdued/50">
            {/* Feature Matcher */}
            <div className="flex justify-between items-center">
              <span className="text-foreground-muted">Feature Matcher</span>
              <div className="flex space-x-1 font-mono text-[10px]">
                {(['SIFT', 'ORB'] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setFeatureMatcher(m)}
                    className={`px-2 py-0.5 rounded ${
                      featureMatcher === m
                        ? 'bg-secondary text-black font-bold'
                        : 'bg-surface border border-border text-foreground-muted'
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>

            {/* Dense Mesher */}
            <div className="flex justify-between items-center">
              <span className="text-foreground-muted">Dense Reconstruction</span>
              <div className="flex space-x-1 font-mono text-[10px]">
                {(['Poisson', 'Delaunay'] as const).map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => setDenseMesher(d)}
                    className={`px-2 py-0.5 rounded ${
                      denseMesher === d
                        ? 'bg-secondary text-black font-bold'
                        : 'bg-surface border border-border text-foreground-muted'
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>

            {/* UV Texture Resolution */}
            <div className="flex justify-between items-center">
              <span className="text-foreground-muted">UV Texture Map</span>
              <div className="flex space-x-1 font-mono text-[10px]">
                {(['1024', '2048', '4096'] as const).map((res) => (
                  <button
                    key={res}
                    type="button"
                    onClick={() => setUvResolution(res)}
                    className={`px-2 py-0.5 rounded ${
                      uvResolution === res
                        ? 'bg-primary text-white font-bold'
                        : 'bg-surface border border-border text-foreground-muted'
                    }`}
                  >
                    {res}
                  </button>
                ))}
              </div>
            </div>

            {/* Topology Repair */}
            <div className="flex justify-between items-center">
              <div>
                <span className="text-foreground-muted block">Topology Repair</span>
                <span className="text-[10px] text-foreground-subtle">
                  Fix non-manifold edges & self-intersections
                </span>
              </div>
              <input
                type="checkbox"
                checked={topologyRepair}
                onChange={(e) => setTopologyRepair(e.target.checked)}
                className="rounded border-border accent-primary"
              />
            </div>

            {/* PBR Estimation */}
            <div className="flex justify-between items-center">
              <div>
                <span className="text-foreground-muted block">PBR Material Estimation</span>
                <span className="text-[10px] text-foreground-subtle">
                  Bake roughness, metallic & tangent normals
                </span>
              </div>
              <input
                type="checkbox"
                checked={pbrEstimation}
                onChange={(e) => setPbrEstimation(e.target.checked)}
                className="rounded border-border accent-secondary"
              />
            </div>
          </div>
        )}
      </div>

      {/* Execution Estimates Summary */}
      <div className="bg-surface border border-border rounded-xl p-3 flex items-center justify-between font-mono text-[11px]">
        <div className="flex items-center space-x-1.5 text-foreground-muted">
          <Clock className="w-3.5 h-3.5 text-amber-400" />
          <span>Est. Duration:</span>
          <span className="text-foreground font-semibold">~{estimate?.estimated_seconds ?? 45}s</span>
        </div>
        <div className="flex items-center space-x-1.5 text-foreground-muted">
          <Layers className="w-3.5 h-3.5 text-secondary" />
          <span>Evidence:</span>
          <span className="text-foreground font-semibold">{evidenceList.length} files</span>
        </div>
      </div>

      {/* Error & Success Messages */}
      {error && (
        <div className="p-3 bg-rose-950/40 border border-rose-800 rounded-xl text-rose-300 text-xs flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-3 bg-emerald-950/40 border border-emerald-800 rounded-xl text-emerald-300 text-xs flex items-center space-x-2">
          <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Primary Generate CTA (NeuroFox & Project Alpha style) */}
      <button
        type="button"
        onClick={handleLaunch}
        disabled={isSubmitting || (engineMode === 'hybrid' && !consentHybrid)}
        className="w-full py-3 px-4 rounded-xl font-bold font-display text-white text-sm bg-gradient-to-r from-primary to-secondary hover:opacity-95 active:scale-[0.99] transition shadow-lg shadow-primary/25 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center space-x-2"
      >
        {isSubmitting ? (
          <>
            <RotateCw className="w-4 h-4 animate-spin" />
            <span>Dispatching Pipeline...</span>
          </>
        ) : (
          <>
            <Play className="w-4 h-4 fill-white" />
            <span>Generate 3D Reconstruction</span>
          </>
        )}
      </button>
    </div>
  );
}
