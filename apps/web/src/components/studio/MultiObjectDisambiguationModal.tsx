'use client';

import React, { useState } from 'react';
import {
  Layers,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Play,
  X,
  Box,
  Eye,
  RefreshCw,
} from 'lucide-react';
import {
  apiClient,
  DisambiguatedInstance,
  MultiObjectDisambiguationReport,
  ReconstructionJob,
} from '@/lib/api-client';

interface MultiObjectDisambiguationModalProps {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
  onJobsDispatched?: (jobs: ReconstructionJob[]) => void;
}

export default function MultiObjectDisambiguationModal({
  projectId,
  isOpen,
  onClose,
  onJobsDispatched,
}: MultiObjectDisambiguationModalProps) {
  const [report, setReport] = useState<MultiObjectDisambiguationReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [selectedInstanceIds, setSelectedInstanceIds] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleScan = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await apiClient.disambiguateScene(projectId);
      setReport(data);
      // Default select all instances
      setSelectedInstanceIds(data.instances.map((i) => i.instance_id));
    } catch (err: any) {
      setError(err.message || 'Failed to disambiguate scene instances');
    } finally {
      setIsLoading(false);
    }
  };

  const toggleInstance = (id: string) => {
    if (selectedInstanceIds.includes(id)) {
      setSelectedInstanceIds(selectedInstanceIds.filter((item) => item !== id));
    } else {
      setSelectedInstanceIds([...selectedInstanceIds, id]);
    }
  };

  const handleDispatch = async () => {
    if (!report || selectedInstanceIds.length === 0) return;
    setIsSubmitting(true);
    setError(null);
    try {
      const targetInstances = report.instances.filter((i) =>
        selectedInstanceIds.includes(i.instance_id)
      );
      const jobs = await apiClient.submitMultiInstanceJobs(projectId, targetInstances);
      setSuccessMsg(`Successfully dispatched ${jobs.length} independent reconstruction jobs!`);
      if (onJobsDispatched) {
        onJobsDispatched(jobs);
      }
      setTimeout(() => {
        setSuccessMsg(null);
        onClose();
      }, 2500);
    } catch (err: any) {
      setError(err.message || 'Failed to dispatch multi-instance jobs');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4 text-xs select-none"
      data-testid="multi-object-modal"
    >
      <div className="bg-surface border border-border rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="p-4 border-b border-border flex items-center justify-between bg-surface-elevated">
          <div className="flex items-center space-x-2">
            <Layers className="w-4 h-4 text-secondary" />
            <div>
              <h2 className="font-bold text-sm text-foreground">
                Multi-Object Detection & Instance Separation
              </h2>
              <p className="text-[10px] text-foreground-muted">
                Isolate distinct physical objects from cluttered scenes into independent 3D assets.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-foreground-muted hover:text-foreground hover:bg-surface"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-4 overflow-y-auto space-y-4 flex-1">
          {error && (
            <div className="p-3 bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 rounded-xl flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-emerald-400" />
              <span>{successMsg}</span>
            </div>
          )}

          {!report && (
            <div className="py-12 text-center space-y-3">
              <Box className="w-10 h-10 text-secondary mx-auto opacity-70" />
              <div className="space-y-1">
                <span className="font-semibold text-foreground text-sm block">
                  Scan Evidence for Multiple Objects
                </span>
                <p className="text-foreground-muted text-[11px] max-w-sm mx-auto">
                  Automatically segment instances across all viewpoints, avoiding mesh bleed between adjacent objects.
                </p>
              </div>
              <button
                type="button"
                onClick={handleScan}
                disabled={isLoading}
                className="px-4 py-2 bg-primary hover:bg-primary-hover text-white rounded-xl font-semibold inline-flex items-center space-x-1.5 shadow-glow-primary transition"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                <span>{isLoading ? 'Scanning Evidence...' : 'Detect & Disambiguate Objects'}</span>
              </button>
            </div>
          )}

          {report && (
            <div className="space-y-3">
              {/* Report Summary */}
              <div className="grid grid-cols-3 gap-2 font-mono text-[11px]">
                <div className="bg-surface-elevated p-2.5 rounded-xl border border-border">
                  <span className="text-[10px] text-foreground-muted block">Instances Found</span>
                  <span className="font-bold text-secondary text-sm">
                    {report.total_instances_found}
                  </span>
                </div>
                <div className="bg-surface-elevated p-2.5 rounded-xl border border-border">
                  <span className="text-[10px] text-foreground-muted block">Scene Complexity</span>
                  <span className="font-bold text-primary-light uppercase">
                    {report.scene_complexity.replace('_', ' ')}
                  </span>
                </div>
                <div className="bg-surface-elevated p-2.5 rounded-xl border border-border">
                  <span className="text-[10px] text-foreground-muted block">Cross-View Tracking</span>
                  <span className="font-bold text-emerald-400">
                    {(report.cross_view_consistency_score * 100).toFixed(0)}% Match
                  </span>
                </div>
              </div>

              {/* Instances List */}
              <div className="space-y-2 pt-1">
                <div className="flex justify-between items-center text-[11px] text-foreground-muted">
                  <span>Detected Object Instances:</span>
                  <div className="space-x-2">
                    <button
                      type="button"
                      onClick={() => setSelectedInstanceIds(report.instances.map((i) => i.instance_id))}
                      className="hover:text-foreground text-[10px]"
                    >
                      Select All
                    </button>
                    <span>•</span>
                    <button
                      type="button"
                      onClick={() => setSelectedInstanceIds([])}
                      className="hover:text-foreground text-[10px]"
                    >
                      Clear
                    </button>
                  </div>
                </div>

                <div className="space-y-1.5">
                  {report.instances.map((inst) => {
                    const isSelected = selectedInstanceIds.includes(inst.instance_id);
                    return (
                      <div
                        key={inst.instance_id}
                        onClick={() => toggleInstance(inst.instance_id)}
                        className={`p-3 rounded-xl border cursor-pointer transition flex items-center justify-between ${
                          isSelected
                            ? 'bg-secondary/15 border-secondary text-white'
                            : 'bg-surface-elevated border-border text-foreground-muted hover:border-border-active hover:text-foreground'
                        }`}
                        data-testid={`instance-item-${inst.instance_id}`}
                      >
                        <div className="flex items-center space-x-2.5">
                          <input
                            type="checkbox"
                            checked={isSelected}
                            onChange={() => {}}
                            className="rounded border-border text-secondary focus:ring-0"
                          />
                          <div>
                            <span className="font-semibold text-xs block text-foreground">
                              {inst.label.toUpperCase()}
                            </span>
                            <span className="text-[10px] font-mono text-foreground-muted">
                              Confidence: {(inst.confidence * 100).toFixed(0)}% • Seen in {inst.evidence_ids.length} views
                            </span>
                          </div>
                        </div>

                        <div className="text-right font-mono text-[10px]">
                          <span
                            className={`px-2 py-0.5 rounded text-[9px] font-semibold ${
                              (inst.spatial_isolation_score || 1.0) > 0.7
                                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                                : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                            }`}
                          >
                            Isolation: {((inst.spatial_isolation_score || 1.0) * 100).toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-3 bg-surface-elevated border-t border-border flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1.5 rounded-xl border border-border text-foreground-muted hover:text-foreground transition"
          >
            Cancel
          </button>

          {report && (
            <button
              type="button"
              onClick={handleDispatch}
              disabled={isSubmitting || selectedInstanceIds.length === 0}
              className="px-4 py-1.5 bg-primary hover:bg-primary-hover disabled:opacity-50 text-white font-semibold rounded-xl inline-flex items-center space-x-1.5 shadow-glow-primary transition"
            >
              <Play className="w-3.5 h-3.5 fill-white" />
              <span>
                {isSubmitting
                  ? 'Dispatching Jobs...'
                  : `Launch ${selectedInstanceIds.length} Independent Reconstructions`}
              </span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
