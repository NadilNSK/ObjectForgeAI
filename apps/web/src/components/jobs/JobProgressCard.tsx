'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Activity,
  CheckCircle2,
  AlertTriangle,
  Ban,
  Clock,
  RefreshCw,
  Terminal,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Box,
  Layers,
  Cpu,
  RotateCw,
} from 'lucide-react';
import { apiClient, ReconstructionJob } from '@/lib/api-client';
import { formatDate } from '@/lib/utils';

interface JobProgressCardProps {
  job: ReconstructionJob;
  projectId: string;
  onRefreshNeeded?: () => void;
}

const PIPELINE_STAGES = [
  { index: 1, key: 'prep', label: 'Evidence Prep' },
  { index: 2, key: 'features', label: 'Feature Match' },
  { index: 3, key: 'sparse', label: 'Sparse SfM' },
  { index: 4, key: 'dense', label: 'Dense MVS' },
  { index: 5, key: 'meshing', label: 'Mesh Surface' },
  { index: 6, key: 'texture', label: 'Texture & PBR' },
  { index: 7, key: 'export', label: 'Packaging' },
];

export default function JobProgressCard({ job, projectId, onRefreshNeeded }: JobProgressCardProps) {
  const [currentJob, setCurrentJob] = useState<ReconstructionJob>(job);
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [displayStage, setDisplayStage] = useState<string>(job.current_stage || 'queued');
  const [stageIndex, setStageIndex] = useState<number>(job.stage_index || 1);
  const [showTelemetry, setShowTelemetry] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [isRetrying, setIsRetrying] = useState(false);

  const statusNormalized = (currentJob.status || '').toUpperCase();
  const isRunning = statusNormalized === 'RUNNING' || statusNormalized === 'PROCESSING' || statusNormalized === 'PENDING';
  const isCompleted = statusNormalized === 'COMPLETED';
  const isFailed = statusNormalized === 'FAILED';
  const isCancelled = statusNormalized === 'CANCELLED';

  // Synchronize incoming prop updates
  useEffect(() => {
    setCurrentJob(job);
    if (job.stage_index) setStageIndex(job.stage_index);
    if (job.display_stage) setDisplayStage(job.display_stage);
  }, [job]);

  // Connect to SSE stream for live updates when job is active
  useEffect(() => {
    if (!isRunning || !projectId || !currentJob.id) return;

    const streamUrl = apiClient.getJobStreamUrl(projectId, currentJob.id);
    const eventSource = new EventSource(streamUrl);

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.error) return;

        setCurrentJob((prev) => ({
          ...prev,
          status: data.status,
          current_stage: data.current_stage,
          progress_percent: data.progress_pct ?? data.progress_percent ?? prev.progress_percent,
          progress_pct: data.progress_pct ?? prev.progress_pct,
          error_message: data.error_message ?? prev.error_message,
        }));

        if (data.display_stage) setDisplayStage(data.display_stage);
        if (data.stage_index) setStageIndex(data.stage_index);
        if (typeof data.elapsed_seconds === 'number') setElapsedSeconds(data.elapsed_seconds);
        if (typeof data.estimated_remaining_seconds === 'number') setRemainingSeconds(data.estimated_remaining_seconds);

        const newStatus = (data.status || '').toUpperCase();
        if (newStatus === 'COMPLETED' || newStatus === 'FAILED' || newStatus === 'CANCELLED') {
          eventSource.close();
          if (onRefreshNeeded) onRefreshNeeded();
        }
      } catch {
        // SSE parsing error
      }
    };

    eventSource.onerror = () => {
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [isRunning, projectId, currentJob.id]);

  // Handle Cancel
  const handleCancel = async () => {
    if (!projectId || isCancelling) return;
    setIsCancelling(true);
    try {
      await apiClient.cancelJob(projectId, currentJob.id);
      setCurrentJob((prev) => ({ ...prev, status: 'CANCELLED', current_stage: 'cancelled_by_user' }));
      if (onRefreshNeeded) onRefreshNeeded();
    } catch {
      // Cancellation error
    } finally {
      setIsCancelling(false);
    }
  };

  // Handle Retry
  const handleRetry = async () => {
    if (!projectId || isRetrying) return;
    setIsRetrying(true);
    try {
      const newJob = await apiClient.retryJob(projectId, currentJob.id);
      setCurrentJob(newJob);
      if (onRefreshNeeded) onRefreshNeeded();
    } catch {
      // Retry error
    } finally {
      setIsRetrying(false);
    }
  };

  const progressVal = currentJob.progress_pct ?? currentJob.progress_percent ?? 0;

  return (
    <div
      className="bg-surface border border-border p-5 rounded-2xl space-y-4 hover:border-border-active transition shadow-sm"
      data-testid={`job-card-${currentJob.id}`}
    >
      {/* Top Bar: Status, Job ID, Mode, Created */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <span
            className={`w-3 h-3 rounded-full shrink-0 ${
              isRunning
                ? 'bg-amber-400 animate-pulse shadow-glow-amber'
                : isCompleted
                ? 'bg-emerald-400 shadow-glow-emerald'
                : isCancelled
                ? 'bg-zinc-500'
                : 'bg-rose-500'
            }`}
          />
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-xs text-foreground font-mono">
                {currentJob.id.slice(0, 10)}...
              </span>
              <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-surface-elevated border border-border text-foreground-muted">
                {currentJob.mode || currentJob.engine_mode}
              </span>
              <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-surface-elevated border border-border text-primary-light">
                {currentJob.quality_profile || 'BALANCED'}
              </span>
              {currentJob.telemetry_json?.execution_device === 'cuda' && (
                <span className="text-[9px] uppercase font-mono px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 font-semibold">
                  CUDA GPU
                </span>
              )}
              {currentJob.telemetry_json?.gpu_fallback_reason && (
                <span className="text-[9px] uppercase font-mono px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 font-semibold" title={currentJob.telemetry_json.gpu_fallback_reason}>
                  CPU FALLBACK
                </span>
              )}
              {currentJob.telemetry_json?.enqueued_queue && (
                <span className="text-[9px] uppercase font-mono px-1.5 py-0.5 rounded bg-surface-elevated border border-border text-secondary">
                  {currentJob.telemetry_json.enqueued_queue}
                </span>
              )}
            </div>
            <p className="text-[11px] text-foreground-muted mt-0.5">
              Initiated: {formatDate(currentJob.created_at)}
            </p>
          </div>
        </div>

        {/* Action Buttons & Status Badge */}
        <div className="flex items-center space-x-2">
          <span
            className={`text-xs font-semibold px-2.5 py-1 rounded-lg border ${
              isRunning
                ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                : isCompleted
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : isCancelled
                ? 'bg-zinc-500/15 text-zinc-400 border-zinc-500/30'
                : 'bg-rose-500/15 text-rose-300 border-rose-500/30'
            }`}
          >
            {currentJob.status}
          </span>

          {isRunning && (
            <button
              onClick={handleCancel}
              disabled={isCancelling}
              className="text-xs px-2.5 py-1 bg-rose-950/40 border border-rose-800 text-rose-300 hover:bg-rose-900/50 rounded-lg transition flex items-center space-x-1"
            >
              <Ban className="w-3.5 h-3.5" />
              <span>{isCancelling ? 'Cancelling...' : 'Cancel'}</span>
            </button>
          )}

          {(isFailed || isCancelled) && (
            <button
              onClick={handleRetry}
              disabled={isRetrying}
              className="text-xs px-2.5 py-1 bg-primary/20 border border-primary/40 text-primary-light hover:bg-primary/30 rounded-lg transition flex items-center space-x-1 font-semibold"
            >
              <RotateCw className={`w-3.5 h-3.5 ${isRetrying ? 'animate-spin' : ''}`} />
              <span>Retry</span>
            </button>
          )}

          {isCompleted && (
            <Link
              href="/"
              className="text-xs px-2.5 py-1 bg-secondary/15 border border-secondary/40 text-secondary hover:bg-secondary/25 rounded-lg transition flex items-center space-x-1 font-semibold"
            >
              <Box className="w-3.5 h-3.5" />
              <span>Open in Studio</span>
            </Link>
          )}
        </div>
      </div>

      {/* 7-Stage Pipeline Stepper (Resfort-inspired) */}
      <div className="pt-2">
        <div className="grid grid-cols-7 gap-1">
          {PIPELINE_STAGES.map((stg) => {
            const isStageDone = isCompleted || (!isFailed && !isCancelled && stageIndex > stg.index);
            const isStageActive = !isCompleted && !isFailed && !isCancelled && stageIndex === stg.index;

            return (
              <div key={stg.key} className="space-y-1.5 text-center">
                <div
                  className={`h-1.5 rounded-full transition-all duration-300 ${
                    isStageDone
                      ? 'bg-secondary'
                      : isStageActive
                      ? 'bg-primary animate-pulse'
                      : 'bg-border'
                  }`}
                />
                <span
                  className={`text-[9px] block truncate font-mono ${
                    isStageDone
                      ? 'text-secondary font-semibold'
                      : isStageActive
                      ? 'text-white font-bold'
                      : 'text-foreground-muted'
                  }`}
                  title={stg.label}
                >
                  {stg.label}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Live Progress Bar & Stage Status */}
      <div className="space-y-1.5 pt-1">
        <div className="flex justify-between items-center text-xs">
          <span className="font-medium text-foreground flex items-center space-x-2">
            <span className="capitalize">{displayStage.replace(/_/g, ' ')}</span>
            {isRunning && <span className="text-[10px] text-foreground-muted">({stageIndex}/7)</span>}
          </span>
          <span className="font-mono text-secondary font-bold">
            {progressVal.toFixed(1)}%
          </span>
        </div>

        <div className="w-full bg-border h-2 rounded-full overflow-hidden">
          <div
            className={`h-full transition-all duration-500 ${
              isCompleted
                ? 'bg-emerald-400'
                : isFailed
                ? 'bg-rose-500'
                : isCancelled
                ? 'bg-zinc-500'
                : 'bg-gradient-to-r from-primary to-secondary'
            }`}
            style={{ width: `${Math.max(3, progressVal)}%` }}
          />
        </div>
      </div>

      {/* Execution Timing & Telemetry Summary */}
      <div className="flex flex-wrap items-center justify-between text-[11px] font-mono text-foreground-muted pt-1 border-t border-border/60">
        <div className="flex items-center space-x-3">
          {elapsedSeconds > 0 && (
            <div className="flex items-center space-x-1">
              <Clock className="w-3 h-3 text-secondary" />
              <span>Elapsed: {elapsedSeconds.toFixed(1)}s</span>
            </div>
          )}
          {isRunning && remainingSeconds !== null && (
            <div className="flex items-center space-x-1 text-primary-light">
              <Activity className="w-3 h-3" />
              <span>Est. Remaining: ~{remainingSeconds.toFixed(0)}s</span>
            </div>
          )}
          {currentJob.evidence_count && (
            <div className="flex items-center space-x-1">
              <Layers className="w-3 h-3 text-foreground-muted" />
              <span>Evidence: {currentJob.evidence_count} files</span>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => setShowTelemetry(!showTelemetry)}
          className="hover:text-white flex items-center space-x-1 transition text-[10px]"
        >
          <Terminal className="w-3 h-3 text-secondary" />
          <span>Telemetry Logs</span>
          {showTelemetry ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
        </button>
      </div>

      {/* Structured Telemetry Drawer */}
      {showTelemetry && (
        <div className="p-3 bg-surface-subdued rounded-xl border border-border text-[11px] font-mono space-y-2">
          <div className="flex justify-between text-foreground-muted">
            <span>Job ID:</span>
            <span className="text-foreground">{currentJob.id}</span>
          </div>
          {currentJob.telemetry_json?.enqueued_queue && (
            <div className="flex justify-between text-foreground-muted">
              <span>Celery Queue:</span>
              <span className="text-secondary">{currentJob.telemetry_json.enqueued_queue}</span>
            </div>
          )}
          {currentJob.telemetry_json?.execution_device && (
            <div className="flex justify-between text-foreground-muted">
              <span>Execution Device:</span>
              <span className="text-foreground">{currentJob.telemetry_json.execution_device.toUpperCase()}</span>
            </div>
          )}
          {currentJob.telemetry_json?.gpu_fallback_reason && (
            <div className="flex justify-between text-foreground-muted">
              <span>GPU Fallback Reason:</span>
              <span className="text-amber-400">{currentJob.telemetry_json.gpu_fallback_reason}</span>
            </div>
          )}
          {currentJob.telemetry_json?.celery_task_id && (
            <div className="flex justify-between text-foreground-muted">
              <span>Celery Task:</span>
              <span className="text-secondary">{currentJob.telemetry_json.celery_task_id}</span>
            </div>
          )}
          <div className="flex justify-between text-foreground-muted">
            <span>Config Snapshot:</span>
            <span className="text-foreground">
              {currentJob.config_json?.quality_profile || 'balanced'} (
              {currentJob.config_json?.parameters?.dense_mesher || 'Poisson'})
            </span>
          </div>
          {currentJob.error_message && (
            <div className="pt-2 border-t border-border/80 text-rose-300">
              <span className="font-semibold block text-rose-400">Failure Diagnostics:</span>
              <p className="whitespace-pre-wrap mt-0.5">{currentJob.error_message}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
