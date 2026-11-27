'use client';

import React, { useState, useEffect } from 'react';
import {
  UploadCloud,
  Sparkles,
  Camera,
  Layers,
  Video,
  Cpu,
  CheckCircle2,
  AlertTriangle,
  Play,
  FileImage,
  RefreshCw,
  Clock,
  Zap,
  ShieldCheck,
  Compass,
  Activity,
  Edit3,
  HelpCircle,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { useAuthStore } from '@/stores/authStore';
import { apiClient, EvidenceItem, ReconstructionJob, EvidenceAnalysisFullResponse } from '@/lib/api-client';
import { formatBytes } from '@/lib/utils';
import CaptureOnboardingModal from '@/components/capture/CaptureOnboardingModal';
import EvidenceReviewDrawer from '@/components/capture/EvidenceReviewDrawer';

export default function LeftPanel() {
  const { activeProject } = useWorkspaceStore();
  const { isAuthenticated } = useAuthStore();

  const [activeTab, setActiveTab] = useState<'generate' | 'evidence'>('generate');
  const [evidenceList, setEvidenceList] = useState<EvidenceItem[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Modals
  const [isOnboardingOpen, setIsOnboardingOpen] = useState(false);
  const [isReviewDrawerOpen, setIsReviewDrawerOpen] = useState(false);
  const [analysisData, setAnalysisData] = useState<EvidenceAnalysisFullResponse | null>(null);

  // Generative Job Form State
  const [engineMode, setEngineMode] = useState<'single_image' | 'photogrammetry' | 'video' | 'hybrid'>('photogrammetry');
  const [qualityProfile, setQualityProfile] = useState<'fast' | 'balanced' | 'high' | 'ultra'>('balanced');
  const [consentHybrid, setConsentHybrid] = useState(false);
  const [isEstimating, setIsEstimating] = useState(false);
  const [estimateData, setEstimateData] = useState<{
    estimated_seconds: number;
    estimated_vram_gb: number;
    recommended_hardware: string;
  } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [jobSuccessMessage, setJobSuccessMessage] = useState<string | null>(null);

  // Load project evidence and quick analysis
  const loadEvidence = async () => {
    if (!activeProject) return;
    try {
      const data = await apiClient.listEvidence(activeProject.id);
      setEvidenceList(data);
      if (data.length > 0) {
        apiClient.analyzeEvidenceFull(activeProject.id).then(setAnalysisData).catch(() => {});
      } else {
        setAnalysisData(null);
      }
    } catch {
      // Evidence fetch failed
    }
  };

  useEffect(() => {
    loadEvidence();
  }, [activeProject]);

  // Handle Multi-file Upload
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!activeProject || !e.target.files) return;
    setIsUploading(true);
    setUploadError(null);

    const files = Array.from(e.target.files);
    try {
      for (const file of files) {
        await apiClient.uploadEvidence(activeProject.id, file);
      }
      await loadEvidence();
    } catch (err: any) {
      setUploadError(err.message || 'Evidence upload failed');
    } finally {
      setIsUploading(false);
      e.target.value = '';
    }
  };

  // Run Real Estimation
  const handleEstimate = async () => {
    if (!activeProject) return;
    setIsEstimating(true);
    try {
      const est = await apiClient.estimateJob(activeProject.id, {
        engine_mode: engineMode,
        quality_profile: qualityProfile,
      });
      setEstimateData(est);
    } catch (err: any) {
      setUploadError(err.message || 'Failed to calculate job estimation');
    } finally {
      setIsEstimating(false);
    }
  };

  // Submit Reconstruction Job
  const handleSubmitJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject) return;
    if (engineMode === 'hybrid' && !consentHybrid) {
      setUploadError('Consent is required for approximate AI completion in Hybrid mode.');
      return;
    }

    setIsSubmitting(true);
    setUploadError(null);
    setJobSuccessMessage(null);

    try {
      const job = await apiClient.submitJob(activeProject.id, {
        engine_mode: engineMode,
        quality_profile: qualityProfile,
        consent_approximate_completion: consentHybrid,
      });
      setJobSuccessMessage(`Job dispatched! ID: ${job.id.slice(0, 8)}... (${job.status})`);
      setTimeout(() => setJobSuccessMessage(null), 5000);
    } catch (err: any) {
      setUploadError(err.message || 'Job submission failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleApplyOnboardingProfile = (prof: 'quick' | 'accurate' | 'professional') => {
    if (prof === 'quick') {
      setEngineMode('single_image');
      setQualityProfile('fast');
    } else if (prof === 'professional') {
      setEngineMode('photogrammetry');
      setQualityProfile('ultra');
    } else {
      setEngineMode('photogrammetry');
      setQualityProfile('balanced');
    }
  };

  return (
    <>
      <aside className="w-80 h-full bg-surface/95 border-r border-border flex flex-col select-none overflow-hidden text-xs">
        {/* Top Panel Header & Mode Switcher */}
        <div className="p-3 border-b border-border space-y-2">
          {/* Quick Capture Assistant Pill Banner */}
          <div className="flex items-center justify-between bg-surface-subdued border border-border p-1.5 rounded-xl">
            <button
              onClick={() => setIsOnboardingOpen(true)}
              className="flex items-center space-x-1.5 text-primary-light hover:text-white px-2 py-1 rounded-lg hover:bg-surface-elevated transition"
            >
              <Compass className="w-3.5 h-3.5" />
              <span className="font-semibold text-[11px]">Capture Guide</span>
            </button>

            {activeProject && (
              <button
                onClick={() => setIsReviewDrawerOpen(true)}
                className="flex items-center space-x-1.5 text-secondary hover:text-white px-2 py-1 rounded-lg hover:bg-surface-elevated transition"
              >
                <Activity className="w-3.5 h-3.5" />
                <span className="font-semibold text-[11px]">
                  Quality {analysisData ? `(${analysisData.overall_readiness})` : ''}
                </span>
              </button>
            )}
          </div>

          <div className="flex space-x-1 bg-surface-subdued p-1 rounded-xl border border-border w-full">
            <button
              onClick={() => setActiveTab('generate')}
              className={`flex-1 py-1.5 rounded-lg font-medium transition flex items-center justify-center space-x-1.5 ${
                activeTab === 'generate'
                  ? 'bg-primary text-white shadow-glow-primary'
                  : 'text-foreground-muted hover:text-white'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Generate 3D</span>
            </button>
            <button
              onClick={() => setActiveTab('evidence')}
              className={`flex-1 py-1.5 rounded-lg font-medium transition flex items-center justify-center space-x-1.5 ${
                activeTab === 'evidence'
                  ? 'bg-surface-elevated text-white'
                  : 'text-foreground-muted hover:text-white'
              }`}
            >
              <Camera className="w-3.5 h-3.5" />
              <span>Evidence ({evidenceList.length})</span>
            </button>
          </div>
        </div>

        {/* Body Area */}
        <div className="flex-1 overflow-y-auto p-4 space-y-5">
          {uploadError && (
            <div className="p-2.5 rounded-xl bg-rose-950/40 border border-rose-800 text-rose-300 text-[11px] flex items-start space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0 text-rose-400 mt-0.5" />
              <span>{uploadError}</span>
            </div>
          )}

          {jobSuccessMessage && (
            <div className="p-2.5 rounded-xl bg-emerald-950/40 border border-emerald-800 text-emerald-300 text-[11px] flex items-start space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400 mt-0.5" />
              <span>{jobSuccessMessage}</span>
            </div>
          )}

          {activeTab === 'generate' ? (
            <form onSubmit={handleSubmitJob} className="space-y-4">
              {/* Engine Mode Selection */}
              <div>
                <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block mb-2">
                  Reconstruction Pipeline
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setEngineMode('photogrammetry')}
                    className={`p-2.5 rounded-xl border text-left transition flex flex-col ${
                      engineMode === 'photogrammetry'
                        ? 'border-primary bg-primary/10 text-white'
                        : 'border-border bg-surface-subdued text-foreground-muted hover:border-border-active'
                    }`}
                  >
                    <span className="font-semibold text-xs text-foreground flex items-center gap-1.5">
                      <Camera className="w-3.5 h-3.5 text-secondary" />
                      Multi-View
                    </span>
                    <span className="text-[10px] text-foreground-muted mt-0.5">SfM + MVS + UV</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setEngineMode('single_image')}
                    className={`p-2.5 rounded-xl border text-left transition flex flex-col ${
                      engineMode === 'single_image'
                        ? 'border-primary bg-primary/10 text-white'
                        : 'border-border bg-surface-subdued text-foreground-muted hover:border-border-active'
                    }`}
                  >
                    <span className="font-semibold text-xs text-foreground flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-primary-light" />
                      Single Photo
                    </span>
                    <span className="text-[10px] text-foreground-muted mt-0.5">TripoSR Neural</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setEngineMode('video')}
                    className={`p-2.5 rounded-xl border text-left transition flex flex-col ${
                      engineMode === 'video'
                        ? 'border-primary bg-primary/10 text-white'
                        : 'border-border bg-surface-subdued text-foreground-muted hover:border-border-active'
                    }`}
                  >
                    <span className="font-semibold text-xs text-foreground flex items-center gap-1.5">
                      <Video className="w-3.5 h-3.5 text-secondary" />
                      Video-to-3D
                    </span>
                    <span className="text-[10px] text-foreground-muted mt-0.5">Turntable keyframes</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setEngineMode('hybrid')}
                    className={`p-2.5 rounded-xl border text-left transition flex flex-col ${
                      engineMode === 'hybrid'
                        ? 'border-primary bg-primary/10 text-white'
                        : 'border-border bg-surface-subdued text-foreground-muted hover:border-border-active'
                    }`}
                  >
                    <span className="font-semibold text-xs text-foreground flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-primary-light" />
                      Hybrid Prior
                    </span>
                    <span className="text-[10px] text-foreground-muted mt-0.5">Sfm + AI prior</span>
                  </button>
                </div>
              </div>

              {/* Quality Profile Picker */}
              <div>
                <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block mb-2">
                  Quality Preset
                </label>
                <div className="grid grid-cols-4 gap-1.5 bg-surface-subdued p-1 rounded-xl border border-border">
                  {(['fast', 'balanced', 'high', 'ultra'] as const).map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setQualityProfile(q)}
                      className={`py-1 rounded-lg text-center font-medium capitalize transition ${
                        qualityProfile === q
                          ? 'bg-surface-elevated text-white font-semibold'
                          : 'text-foreground-muted hover:text-white'
                      }`}
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>

              {/* Hybrid Mode Consent Checkbox */}
              {engineMode === 'hybrid' && (
                <div className="p-3 rounded-xl bg-primary/10 border border-primary/30 space-y-2">
                  <div className="flex items-center space-x-2 text-primary-light font-semibold">
                    <ShieldCheck className="w-4 h-4" />
                    <span>Hybrid Provenance Consent</span>
                  </div>
                  <p className="text-[10px] text-foreground-muted leading-relaxed">
                    Hybrid mode completes unobserved surface regions with AI priors while tracking physical evidence.
                  </p>
                  <label className="flex items-center space-x-2 cursor-pointer mt-1">
                    <input
                      type="checkbox"
                      checked={consentHybrid}
                      onChange={(e) => setConsentHybrid(e.target.checked)}
                      className="rounded border-border bg-surface text-primary focus:ring-0"
                    />
                    <span className="text-[11px] text-foreground">
                      Consent to approximate AI completion
                    </span>
                  </label>
                </div>
              )}

              {/* Estimation Card */}
              <div className="bg-surface-subdued p-3 rounded-xl border border-border space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider">
                    Resource Estimation
                  </span>
                  <button
                    type="button"
                    onClick={handleEstimate}
                    disabled={isEstimating || !activeProject}
                    className="text-secondary hover:underline text-[11px] flex items-center space-x-1"
                  >
                    <RefreshCw className={`w-3 h-3 ${isEstimating ? 'animate-spin' : ''}`} />
                    <span>Estimate</span>
                  </button>
                </div>

                {estimateData ? (
                  <div className="grid grid-cols-2 gap-2 pt-1 font-mono text-[11px]">
                    <div className="bg-surface p-2 rounded-lg border border-border">
                      <span className="text-foreground-muted block text-[10px]">Runtime</span>
                      <span className="text-foreground font-semibold">
                        ~{estimateData.estimated_seconds}s
                      </span>
                    </div>
                    <div className="bg-surface p-2 rounded-lg border border-border">
                      <span className="text-foreground-muted block text-[10px]">VRAM / HW</span>
                      <span className="text-foreground font-semibold">
                        {estimateData.estimated_vram_gb} GB ({estimateData.recommended_hardware})
                      </span>
                    </div>
                  </div>
                ) : (
                  <p className="text-[10px] text-foreground-muted">
                    Click estimate to evaluate compute and memory requirements.
                  </p>
                )}
              </div>

              {/* Submit Button */}
              <button
                type="submit"
                disabled={isSubmitting || !activeProject}
                className="w-full py-2.5 rounded-xl font-semibold bg-primary hover:bg-primary-hover text-white shadow-glow-primary transition flex items-center justify-center space-x-2 disabled:opacity-50"
              >
                {isSubmitting ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Dispatching to Engine...</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-white" />
                    <span>Generate 3D Model</span>
                  </>
                )}
              </button>
            </form>
          ) : (
            /* Evidence File Management */
            <div className="space-y-4">
              {/* Upload Dropzone */}
              <label className="block border-2 border-dashed border-border hover:border-primary/50 bg-surface-subdued hover:bg-surface rounded-2xl p-5 text-center cursor-pointer transition">
                <UploadCloud className="w-6 h-6 text-foreground-muted mx-auto mb-2" />
                <span className="font-semibold text-foreground block">Drop evidence files</span>
                <span className="text-[10px] text-foreground-muted block mt-0.5">
                  PNG, JPG, WEBP, MP4, MOV (Multi-view or video)
                </span>
                <input
                  type="file"
                  multiple
                  accept="image/*,video/*"
                  onChange={handleFileUpload}
                  disabled={isUploading || !activeProject}
                  className="hidden"
                />
              </label>

              {isUploading && (
                <div className="flex items-center space-x-2 text-secondary text-xs">
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Uploading evidence to MinIO...</span>
                </div>
              )}

              {/* Evidence Review Action Bar */}
              {evidenceList.length > 0 && (
                <button
                  type="button"
                  onClick={() => setIsReviewDrawerOpen(true)}
                  className="w-full py-2 px-3 rounded-xl bg-secondary/15 hover:bg-secondary/25 border border-secondary/30 text-secondary font-semibold flex items-center justify-center space-x-2 transition"
                >
                  <Activity className="w-3.5 h-3.5" />
                  <span>Review Evidence Quality &amp; Targets ({evidenceList.length})</span>
                </button>
              )}

              {/* Evidence List */}
              <div className="space-y-2">
                <span className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block">
                  Evidence Files ({evidenceList.length})
                </span>
                {evidenceList.length === 0 ? (
                  <div className="text-center py-6 text-foreground-muted text-xs border border-dashed border-border rounded-xl">
                    No evidence uploaded for this project.
                  </div>
                ) : (
                  evidenceList.map((item) => (
                    <div
                      key={item.id}
                      className="p-2.5 bg-surface-subdued border border-border hover:border-border-active rounded-xl flex items-center justify-between"
                    >
                      <div className="flex items-center space-x-2.5 truncate">
                        <FileImage className="w-4 h-4 text-primary-light shrink-0" />
                        <div className="truncate">
                          <p className="font-medium text-foreground truncate">{item.file_name}</p>
                          <p className="text-[10px] text-foreground-muted font-mono">
                            {formatBytes(item.file_size)} • {item.file_type.toUpperCase()}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center space-x-1.5 shrink-0">
                        {item.quality_score ? (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-secondary/10 text-secondary border border-secondary/20">
                            Q: {Math.round(item.quality_score * 100)}%
                          </span>
                        ) : (
                          <span className="text-[10px] font-mono text-foreground-muted">Ready</span>
                        )}
                        <button
                          type="button"
                          onClick={() => setIsReviewDrawerOpen(true)}
                          title="Inspect Target & Quality"
                          className="p-1 rounded text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
                        >
                          <Edit3 className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* Onboarding Guidance Modal */}
      <CaptureOnboardingModal
        isOpen={isOnboardingOpen}
        onClose={() => setIsOnboardingOpen(false)}
        onSelectProfile={handleApplyOnboardingProfile}
      />

      {/* Evidence Review & Quality Drawer */}
      {activeProject && (
        <EvidenceReviewDrawer
          projectId={activeProject.id}
          isOpen={isReviewDrawerOpen}
          onClose={() => setIsReviewDrawerOpen(false)}
          onLaunchReconstruction={(mode) => {
            setEngineMode(mode as any);
            setActiveTab('generate');
          }}
        />
      )}
    </>
  );
}
