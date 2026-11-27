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
import LiveCameraCaptureModal from '@/components/camera/LiveCameraCaptureModal';
import EvidenceWorkspace from '@/components/evidence/EvidenceWorkspace';
import EvidenceInspectionModal from '@/components/evidence/EvidenceInspectionModal';
import ReconstructionConfigPanel from './ReconstructionConfigPanel';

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
  const [isLiveCameraOpen, setIsLiveCameraOpen] = useState(false);
  const [isWorkspaceOpen, setIsWorkspaceOpen] = useState(false);
  const [inspectedItem, setInspectedItem] = useState<EvidenceItem | null>(null);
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
    const projId = activeProject?.id || 'sandbox-session';
    try {
      const data = await apiClient.listEvidence(projId);
      setEvidenceList(data);
      if (data.length > 0) {
        apiClient.analyzeEvidenceFull(projId).then(setAnalysisData).catch(() => {});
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

            <button
              onClick={() => setIsLiveCameraOpen(true)}
              className="flex items-center space-x-1.5 text-emerald-400 hover:text-white px-2 py-1 rounded-lg hover:bg-surface-elevated transition"
            >
              <Camera className="w-3.5 h-3.5" />
              <span className="font-semibold text-[11px]">Live Camera</span>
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
            <ReconstructionConfigPanel
              projectId={activeProject?.id || 'sandbox-session'}
              evidenceList={evidenceList}
              onJobSubmitted={(job) => {
                setJobSuccessMessage(`Job dispatched! Stage: ${job.current_stage || 'queued'}`);
              }}
            />
          ) : (
            /* Evidence File Management */
            <div className="space-y-4">
              {/* Live Camera Quick Launch Banner */}
              <button
                type="button"
                onClick={() => setIsLiveCameraOpen(true)}
                className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-secondary/15 to-primary/15 border border-secondary/30 hover:border-secondary text-white font-semibold flex items-center justify-center space-x-2 transition shadow"
              >
                <Camera className="w-4 h-4 text-secondary" />
                <span>Launch Live Camera Viewfinder</span>
              </button>

              {/* Full Evidence Workspace Launcher */}
              <button
                type="button"
                onClick={() => setIsWorkspaceOpen(true)}
                className="w-full py-2 px-3 rounded-xl bg-primary/20 hover:bg-primary/30 border border-primary/40 text-primary-light font-semibold flex items-center justify-center space-x-2 transition shadow"
              >
                <Layers className="w-4 h-4 text-primary-light" />
                <span>Open Evidence Workspace ({evidenceList.length})</span>
              </button>

              {/* Upload Dropzone */}
              <label className="block border-2 border-dashed border-border hover:border-primary/50 bg-surface-subdued hover:bg-surface rounded-2xl p-5 text-center cursor-pointer transition">
                <UploadCloud className="w-6 h-6 text-foreground-muted mx-auto mb-2" />
                <span className="font-semibold text-foreground block">Drop evidence files</span>
                <span className="text-[10px] text-foreground-muted block mt-0.5">
                  PNG, JPG, WEBP, MP4, MOV, WEBM (Multi-view or video)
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
                      onClick={() => setInspectedItem(item)}
                      className="p-2.5 bg-surface-subdued border border-border hover:border-border-active rounded-xl flex items-center justify-between cursor-pointer transition"
                    >
                      <div className="flex items-center space-x-2.5 truncate">
                        <FileImage className="w-4 h-4 text-primary-light shrink-0" />
                        <div className="truncate">
                          <p className="font-medium text-foreground truncate">{item.file_name || item.filename}</p>
                          <p className="text-[10px] text-foreground-muted font-mono">
                            {formatBytes(item.file_size_bytes || item.file_size || 0)} • {item.file_type.toUpperCase()}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center space-x-1.5 shrink-0" onClick={(e) => e.stopPropagation()}>
                        {item.quality_score ? (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-secondary/10 text-secondary border border-secondary/20">
                            Q: {Math.round(item.quality_score * 100)}%
                          </span>
                        ) : (
                          <span className="text-[10px] font-mono text-foreground-muted">Ready</span>
                        )}
                        <button
                          type="button"
                          onClick={() => setInspectedItem(item)}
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
        onOpenLiveCamera={() => setIsLiveCameraOpen(true)}
      />

      {/* Live Camera Modal */}
      <LiveCameraCaptureModal
        projectId={activeProject?.id || 'sandbox-session'}
        isOpen={isLiveCameraOpen}
        onClose={() => setIsLiveCameraOpen(false)}
        onEvidenceSubmitted={() => loadEvidence()}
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

      {/* Dedicated Evidence Workspace Modal */}
      {isWorkspaceOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-3 md:p-6 bg-black/85 backdrop-blur-md animate-fade-in">
          <div className="bg-surface border border-border w-full max-w-7xl h-[92vh] rounded-2xl shadow-2xl flex flex-col overflow-hidden relative">
            <button
              onClick={() => setIsWorkspaceOpen(false)}
              className="absolute top-4 right-4 z-30 p-2 rounded-xl bg-surface-elevated/90 text-foreground-muted hover:text-white border border-border transition"
            >
              ✕
            </button>
            <EvidenceWorkspace
              projectId={activeProject?.id || 'sandbox-session'}
              projectName={activeProject?.name || 'Sandbox Project'}
              onLaunchReconstruction={(ids) => {
                setIsWorkspaceOpen(false);
                setActiveTab('generate');
              }}
            />
          </div>
        </div>
      )}

      {/* Evidence Inspection Modal */}
      <EvidenceInspectionModal
        projectId={activeProject?.id || 'sandbox-session'}
        evidenceItem={inspectedItem}
        isOpen={!!inspectedItem}
        onClose={() => setInspectedItem(null)}
        onItemUpdated={() => loadEvidence()}
        onRetakeRequested={(item) => {
          setIsLiveCameraOpen(true);
        }}
      />
    </>
  );
}
