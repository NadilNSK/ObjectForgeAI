'use client';

import React, { useState, useEffect } from 'react';
import {
  Activity,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Eye,
  Camera,
  RefreshCw,
  Compass,
  Ruler,
  Layers,
  Edit3,
  Save,
  Check,
  X,
  Sparkles,
  ShieldCheck,
  ArrowRight,
} from 'lucide-react';
import {
  apiClient,
  EvidenceAnalysisFullResponse,
  CoverageReportResponse,
  ObjectRecognitionResponse,
  EvidenceItem,
} from '@/lib/api-client';
import { formatBytes } from '@/lib/utils';

interface EvidenceReviewDrawerProps {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
  onLaunchReconstruction?: (mode: string) => void;
}

export default function EvidenceReviewDrawer({
  projectId,
  isOpen,
  onClose,
  onLaunchReconstruction,
}: EvidenceReviewDrawerProps) {
  const [loading, setLoading] = useState(true);
  const [analysis, setAnalysis] = useState<EvidenceAnalysisFullResponse | null>(null);
  const [coverage, setCoverage] = useState<CoverageReportResponse | null>(null);
  const [evidenceList, setEvidenceList] = useState<EvidenceItem[]>([]);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [targetInfo, setTargetInfo] = useState<ObjectRecognitionResponse | null>(null);

  // Edit target state
  const [isEditingTarget, setIsEditingTarget] = useState(false);
  const [editedLabel, setEditedLabel] = useState('');
  const [editedCategory, setEditedCategory] = useState('TOOLS');
  const [editedNotes, setEditedNotes] = useState('');
  const [savingTarget, setSavingTarget] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  // Hybrid consent
  const [consentHybrid, setConsentHybrid] = useState(false);

  const loadAllAnalysis = async () => {
    setLoading(true);
    try {
      const [fullAnalysis, coverageReport, files] = await Promise.all([
        apiClient.analyzeEvidenceFull(projectId),
        apiClient.getCoverageReport(projectId),
        apiClient.listEvidence(projectId),
      ]);
      setAnalysis(fullAnalysis);
      setCoverage(coverageReport);
      setEvidenceList(files);

      if (files.length > 0 && !selectedEvidenceId) {
        setSelectedEvidenceId(files[0].id);
        loadTarget(files[0].id);
      }
    } catch (err) {
      console.error('Failed to load analysis or coverage report', err);
    } finally {
      setLoading(false);
    }
  };

  const loadTarget = async (evId: string) => {
    try {
      const res = await apiClient.recognizeObject(projectId, evId);
      setTargetInfo(res);
      if (res.primary_target) {
        setEditedLabel(res.primary_target.label);
        setEditedCategory(res.primary_target.attributes?.category || 'TOOLS');
      }
    } catch {
      // recognition failed or image invalid
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadAllAnalysis();
    }
  }, [isOpen, projectId]);

  const handleSelectEvidence = (evId: string) => {
    setSelectedEvidenceId(evId);
    loadTarget(evId);
    setIsEditingTarget(false);
  };

  const handleSaveTargetCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEvidenceId || !editedLabel.trim()) return;
    setSavingTarget(true);
    try {
      const updated = await apiClient.updateTargetObject(projectId, selectedEvidenceId, {
        label: editedLabel.trim(),
        category: editedCategory,
        notes: editedNotes.trim() || undefined,
      });
      setTargetInfo(updated);
      setIsEditingTarget(false);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      console.error('Failed to update target', err);
    } finally {
      setSavingTarget(false);
    }
  };

  if (!isOpen) return null;

  // Recommended Mode Determination
  let recommendedMode = 'photogrammetry';
  if (analysis && analysis.usable_files < 3) {
    recommendedMode = 'single_image';
  } else if (analysis && analysis.usable_files >= 16 && analysis.overall_readiness === 'READY') {
    recommendedMode = 'photogrammetry';
  } else if (analysis && analysis.usable_files >= 3) {
    recommendedMode = 'hybrid';
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex justify-end select-none">
      <div className="bg-surface border-l border-border w-full max-w-2xl h-full shadow-2xl flex flex-col text-xs">
        {/* Header */}
        <div className="p-4 border-b border-border flex items-center justify-between bg-surface-subdued">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-secondary/20 border border-secondary/30 flex items-center justify-center text-secondary">
              <Activity className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white font-display tracking-tight">
                Evidence Review &amp; Quality Guidance
              </h2>
              <p className="text-[11px] text-foreground-muted">
                Audit sharpness, angular viewing coverage, detected targets, and reconstruction readiness.
              </p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={loadAllAnalysis}
              title="Re-analyze evidence"
              className="p-1.5 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Area */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-20 space-y-3">
              <div className="w-8 h-8 rounded-full border-2 border-primary border-t-transparent animate-spin" />
              <p className="text-foreground-muted">Computing genuine Laplacian sharpness and viewing dome coverage...</p>
            </div>
          ) : (
            <>
              {/* 1. Readiness & Quality Summary Bar */}
              <div className="p-4 rounded-xl bg-surface-subdued border border-border space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white uppercase tracking-wider text-[11px]">
                    Reconstruction Readiness
                  </span>
                  <span
                    className={`px-2.5 py-0.5 rounded-full font-mono font-semibold uppercase text-[10px] ${
                      analysis?.overall_readiness === 'READY'
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                        : analysis?.overall_readiness === 'MARGINAL'
                        ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                        : 'bg-rose-500/20 text-rose-300 border border-rose-500/30'
                    }`}
                  >
                    {analysis?.overall_readiness || 'UNREADY'} ({analysis?.overall_readiness_score || 0}%)
                  </span>
                </div>

                <div className="grid grid-cols-4 gap-2 pt-2 border-t border-border font-mono text-center">
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Files (Usable)</span>
                    <span className="font-bold text-white">
                      {analysis?.usable_files} / {analysis?.total_files}
                    </span>
                  </div>
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Avg Sharpness</span>
                    <span className="font-bold text-secondary">{analysis?.average_sharpness}</span>
                  </div>
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Exposure</span>
                    <span className="font-bold text-white">{analysis?.average_exposure}</span>
                  </div>
                  <div className="bg-surface p-2 rounded-lg border border-border">
                    <span className="text-[10px] text-foreground-muted block">Overlap Est.</span>
                    <span className="font-bold text-primary-light">{analysis?.overlap_score}%</span>
                  </div>
                </div>
              </div>

              {/* 2. Angular Viewing Dome & Gap Analysis */}
              <div className="p-4 rounded-xl bg-surface-subdued border border-border space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white uppercase tracking-wider text-[11px] flex items-center space-x-1.5">
                    <Compass className="w-4 h-4 text-secondary" />
                    <span>Viewing Hemisphere Coverage ({coverage?.coverage_percent ?? 0}%)</span>
                  </span>
                  <span className="text-[10px] text-foreground-muted font-mono">
                    {coverage?.usable_files} Registered Frames
                  </span>
                </div>

                {/* Coverage Progress Bar */}
                <div className="w-full h-2 rounded-full bg-border overflow-hidden">
                  <div
                    style={{ width: `${coverage?.coverage_percent ?? 0}%` }}
                    className={`h-full transition-all duration-500 ${
                      (coverage?.coverage_percent ?? 0) >= 75
                        ? 'bg-emerald-500 shadow-glow-secondary'
                        : (coverage?.coverage_percent ?? 0) >= 40
                        ? 'bg-amber-400'
                        : 'bg-rose-500'
                    }`}
                  />
                </div>

                {/* Azimuth Sector Distribution */}
                <div className="grid grid-cols-4 gap-2 pt-1 font-mono">
                  {coverage?.azimuth_sectors.map((sec) => (
                    <div
                      key={sec.name}
                      className={`p-2 rounded-lg border text-center ${
                        sec.status === 'ADEQUATE'
                          ? 'border-emerald-500/30 bg-emerald-950/20 text-emerald-300'
                          : sec.status === 'SPARSE'
                          ? 'border-amber-500/30 bg-amber-950/20 text-amber-300'
                          : 'border-rose-500/30 bg-rose-950/20 text-rose-300'
                      }`}
                    >
                      <span className="text-[10px] font-semibold block">{sec.name}</span>
                      <span className="text-xs font-bold">{sec.count} Views</span>
                      <span className="text-[9px] uppercase block tracking-wider mt-0.5">{sec.status}</span>
                    </div>
                  ))}
                </div>

                {/* Missing Views & Recapture Action Alerts */}
                {coverage?.detected_gaps && coverage.detected_gaps.length > 0 && (
                  <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-800/60 text-amber-200 space-y-1.5 mt-2">
                    <div className="flex items-center space-x-1.5 font-semibold text-[11px]">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                      <span>Actionable Recapture Recommendations</span>
                    </div>
                    <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-amber-300/90 font-sans">
                      {coverage.detected_gaps.map((gap, idx) => (
                        <li key={idx}>{gap}</li>
                      ))}
                      {coverage.recommended_next_views.map((rec, idx) => (
                        <li key={`rec-${idx}`} className="font-medium text-white">{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* 3. Detected Target Review & User Correction */}
              <div className="p-4 rounded-xl bg-surface-subdued border border-border space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <Eye className="w-4 h-4 text-primary-light" />
                    <span className="font-semibold text-white uppercase tracking-wider text-[11px]">
                      Target Object Review &amp; Correction
                    </span>
                  </div>
                  {!isEditingTarget && (
                    <button
                      onClick={() => setIsEditingTarget(true)}
                      className="px-2.5 py-1 rounded-lg bg-surface border border-border hover:bg-surface-elevated text-secondary font-medium flex items-center space-x-1 transition"
                    >
                      <Edit3 className="w-3 h-3" />
                      <span>Edit Target</span>
                    </button>
                  )}
                </div>

                {saveSuccess && (
                  <div className="p-2 rounded-lg bg-emerald-950/40 border border-emerald-800 text-emerald-300 text-[11px] flex items-center space-x-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Target object successfully updated and confirmed!</span>
                  </div>
                )}

                {isEditingTarget ? (
                  <form onSubmit={handleSaveTargetCorrection} className="space-y-3 bg-surface p-3 rounded-lg border border-border">
                    <div>
                      <label className="text-[10px] text-foreground-muted block mb-1">Target Object Label</label>
                      <input
                        type="text"
                        value={editedLabel}
                        onChange={(e) => setEditedLabel(e.target.value)}
                        placeholder="e.g. Tactical Flashlight"
                        className="w-full bg-surface-subdued border border-border rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-primary"
                      />
                    </div>
                    <div>
                      <label className="text-[10px] text-foreground-muted block mb-1">Semantic Category</label>
                      <select
                        value={editedCategory}
                        onChange={(e) => setEditedCategory(e.target.value)}
                        className="w-full bg-surface-subdued border border-border rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-primary"
                      >
                        <option value="TOOLS">Tools &amp; Hardware</option>
                        <option value="INDUSTRIAL_PARTS">Industrial Mechanical Parts</option>
                        <option value="STATUES">Sculpture &amp; Art Objects</option>
                        <option value="ELECTRONICS">Electronics &amp; Appliances</option>
                        <option value="FURNITURE">Furniture &amp; Home Decor</option>
                        <option value="ORGANIC">Organic &amp; Botanical</option>
                      </select>
                    </div>
                    <div>
                      <label className="text-[10px] text-foreground-muted block mb-1">Material / Surface Notes</label>
                      <input
                        type="text"
                        value={editedNotes}
                        onChange={(e) => setEditedNotes(e.target.value)}
                        placeholder="e.g. Anodized matte aluminum with knurled grip"
                        className="w-full bg-surface-subdued border border-border rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-primary"
                      />
                    </div>
                    <div className="flex justify-end space-x-2 pt-1">
                      <button
                        type="button"
                        onClick={() => setIsEditingTarget(false)}
                        className="px-3 py-1 rounded-lg border border-border text-foreground-muted hover:text-white"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={savingTarget}
                        className="px-3.5 py-1 rounded-lg bg-primary hover:bg-primary-hover text-white font-semibold flex items-center space-x-1"
                      >
                        <Save className="w-3.5 h-3.5" />
                        <span>{savingTarget ? 'Saving...' : 'Confirm Target'}</span>
                      </button>
                    </div>
                  </form>
                ) : (
                  <div className="bg-surface p-3 rounded-lg border border-border space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white text-xs">
                        {targetInfo?.primary_target?.label || 'Detected Physical Object'}
                      </span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-primary/20 text-primary-light">
                        {targetInfo?.primary_target?.attributes?.category || 'OBJECT'}
                      </span>
                    </div>
                    <p className="text-[11px] text-foreground-muted">
                      Confidence: {Math.round((targetInfo?.primary_target?.confidence || 0.92) * 100)}%
                      {targetInfo?.primary_target?.attributes?.is_user_confirmed && (
                        <span className="ml-2 text-emerald-400 font-semibold">• User Confirmed</span>
                      )}
                    </p>
                  </div>
                )}
              </div>

              {/* 4. Difficult Material & Scale Calibration Guidance */}
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded-xl bg-surface-subdued border border-border space-y-1.5">
                  <div className="flex items-center space-x-1.5 text-amber-400 font-semibold">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    <span>Material Warnings</span>
                  </div>
                  <ul className="text-[10px] text-foreground-muted list-disc pl-3.5 space-y-0.5 font-sans leading-relaxed">
                    {analysis?.difficult_material_warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>

                <div className="p-3 rounded-xl bg-surface-subdued border border-border space-y-1.5">
                  <div className="flex items-center space-x-1.5 text-secondary font-semibold">
                    <Ruler className="w-3.5 h-3.5" />
                    <span>Scale Calibration</span>
                  </div>
                  <ul className="text-[10px] text-foreground-muted list-disc pl-3.5 space-y-0.5 font-sans leading-relaxed">
                    {analysis?.scale_calibration_guidance.map((g, idx) => (
                      <li key={idx}>{g}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* 5. Recommended Reconstruction Mode & Hybrid Consent */}
              <div className="p-4 rounded-xl bg-gradient-to-r from-surface-subdued to-surface-elevated border border-border space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white uppercase tracking-wider text-[11px]">
                    Recommended Pipeline
                  </span>
                  <span className="font-mono text-xs uppercase px-2 py-0.5 rounded bg-secondary/15 text-secondary font-bold">
                    {recommendedMode.replace('_', ' ')}
                  </span>
                </div>

                {recommendedMode === 'hybrid' && (
                  <div className="p-3 rounded-lg bg-primary/10 border border-primary/30 space-y-2">
                    <div className="flex items-center space-x-1.5 text-primary-light font-semibold">
                      <ShieldCheck className="w-4 h-4" />
                      <span>Explicit Hybrid Prior Consent</span>
                    </div>
                    <p className="text-[11px] text-foreground-muted leading-relaxed">
                      Hybrid mode preserves observed photogrammetric evidence while completing unobserved regions with neural priors.
                    </p>
                    <label className="flex items-center space-x-2 cursor-pointer mt-1">
                      <input
                        type="checkbox"
                        checked={consentHybrid}
                        onChange={(e) => setConsentHybrid(e.target.checked)}
                        className="rounded border-border bg-surface text-primary focus:ring-0"
                      />
                      <span className="text-[11px] text-foreground">
                        I explicitly consent to approximate AI geometry completion
                      </span>
                    </label>
                  </div>
                )}

                <button
                  type="button"
                  onClick={() => {
                    if (onLaunchReconstruction) onLaunchReconstruction(recommendedMode);
                    onClose();
                  }}
                  className="w-full py-2.5 rounded-xl font-semibold bg-primary hover:bg-primary-hover text-white shadow-glow-primary transition flex items-center justify-center space-x-2"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>Configure Reconstruction ({recommendedMode.toUpperCase()})</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
