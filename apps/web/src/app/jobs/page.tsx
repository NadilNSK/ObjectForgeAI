'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Activity,
  CheckCircle2,
  AlertTriangle,
  Clock,
  RefreshCw,
  Ban,
  Cpu,
  Layers,
  ArrowRight,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { apiClient, ReconstructionJob } from '@/lib/api-client';
import { formatDate } from '@/lib/utils';

export default function JobsPage() {
  const { activeProject } = useWorkspaceStore();
  const [jobs, setJobs] = useState<ReconstructionJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadJobs = async () => {
    if (!activeProject) {
      setIsLoading(false);
      return;
    }
    try {
      const data = await apiClient.listJobs(activeProject.id);
      setJobs(data);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch reconstruction jobs');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    const interval = setInterval(loadJobs, 5000); // Live poll queue
    return () => clearInterval(interval);
  }, [activeProject?.id]);

  const handleCancel = async (jobId: string) => {
    if (!activeProject) return;
    try {
      await apiClient.cancelJob(activeProject.id, jobId);
      await loadJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to cancel job');
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 md:p-8 max-w-6xl mx-auto space-y-8 select-none">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border pb-6">
        <div>
          <h1 className="text-2xl font-bold font-display tracking-tight text-white flex items-center gap-2.5">
            <Activity className="w-6 h-6 text-secondary" />
            <span>Reconstruction Queue & Monitor</span>
          </h1>
          <p className="text-xs text-foreground-muted mt-1">
            Real-time pipeline monitoring with Celery task execution, SSE event streaming, and stage tracking.
          </p>
        </div>

        <button
          onClick={loadJobs}
          disabled={isLoading}
          className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-surface border border-border text-xs text-foreground-muted hover:text-white transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="p-3 text-xs text-rose-300 bg-rose-950/40 border border-rose-800 rounded-xl">
          {error}
        </div>
      )}

      {/* Jobs List */}
      <div className="space-y-4">
        {!activeProject ? (
          <div className="border border-dashed border-border rounded-2xl p-10 text-center text-foreground-muted text-xs">
            Please select a project to view its reconstruction pipeline jobs.
          </div>
        ) : jobs.length === 0 ? (
          <div className="border border-dashed border-border rounded-2xl p-10 text-center text-foreground-muted text-xs space-y-2">
            <Layers className="w-8 h-8 text-foreground-muted mx-auto opacity-50" />
            <p>No reconstruction jobs found for &ldquo;{activeProject.name}&rdquo;.</p>
            <Link
              href="/"
              className="text-secondary hover:underline inline-block mt-2 font-medium"
            >
              Launch a reconstruction in the Studio &rarr;
            </Link>
          </div>
        ) : (
          <div className="space-y-3">
            {jobs.map((job) => {
              const isRunning = job.status === 'RUNNING' || job.status === 'PENDING';
              const isCompleted = job.status === 'COMPLETED';
              const isFailed = job.status === 'FAILED';

              return (
                <div
                  key={job.id}
                  className="bg-surface border border-border p-5 rounded-2xl space-y-4 hover:border-border-active transition"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center space-x-3">
                      <span
                        className={`w-2.5 h-2.5 rounded-full ${
                          isRunning
                            ? 'bg-amber-400 animate-pulse'
                            : isCompleted
                            ? 'bg-emerald-400'
                            : 'bg-rose-500'
                        }`}
                      />
                      <div>
                        <div className="flex items-center space-x-2">
                          <h3 className="font-bold text-xs text-foreground font-mono">
                            {job.id.slice(0, 12)}...
                          </h3>
                          <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-surface-elevated border border-border text-foreground-muted">
                            {job.engine_mode}
                          </span>
                          <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-surface-elevated border border-border text-foreground-muted">
                            {job.quality_profile}
                          </span>
                        </div>
                        <p className="text-[11px] text-foreground-muted mt-0.5">
                          Started: {formatDate(job.created_at)}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center space-x-3">
                      <span
                        className={`text-xs font-semibold px-2.5 py-1 rounded-lg ${
                          isRunning
                            ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                            : isCompleted
                            ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                            : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                        }`}
                      >
                        {job.status}
                      </span>

                      {isRunning && (
                        <button
                          onClick={() => handleCancel(job.id)}
                          className="px-2.5 py-1 rounded-lg bg-rose-950/40 hover:bg-rose-900 border border-rose-800 text-rose-300 text-xs flex items-center space-x-1 transition"
                        >
                          <Ban className="w-3 h-3" />
                          <span>Cancel</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Progress Bar & Stage */}
                  <div className="space-y-1.5">
                    <div className="flex justify-between text-[11px] text-foreground-muted font-mono">
                      <span>Stage: {job.current_stage || 'Initializing Pipeline'}</span>
                      <span>{job.progress_percent}%</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-surface-subdued overflow-hidden border border-border">
                      <div
                        style={{ width: `${job.progress_percent}%` }}
                        className={`h-full transition-all duration-500 ${
                          isCompleted
                            ? 'bg-emerald-500'
                            : isFailed
                            ? 'bg-rose-500'
                            : 'bg-gradient-to-r from-primary to-secondary'
                        }`}
                      />
                    </div>
                    {job.stage_message && (
                      <p className="text-[10px] text-foreground-muted italic">
                        &ldquo;{job.stage_message}&rdquo;
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
