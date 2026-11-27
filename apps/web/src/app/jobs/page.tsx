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
  Search,
  Filter,
  Box,
  Play,
  RotateCw,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { apiClient, ReconstructionJob } from '@/lib/api-client';
import JobProgressCard from '@/components/jobs/JobProgressCard';

type StatusFilter = 'ALL' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';

export default function JobsPage() {
  const { activeProject } = useWorkspaceStore();
  const [jobs, setJobs] = useState<ReconstructionJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters & Search
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [modeFilter, setModeFilter] = useState<string>('ALL');

  const projectId = activeProject?.id || 'sandbox-session';

  const loadJobs = async () => {
    try {
      const data = await apiClient.listJobs(projectId);
      setJobs(data);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch reconstruction jobs');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    const interval = setInterval(loadJobs, 5000); // Polling sync alongside SSE
    return () => clearInterval(interval);
  }, [projectId]);

  // Filter Jobs
  const filteredJobs = jobs.filter((job) => {
    const status = (job.status || '').toUpperCase();
    const isRunning = status === 'RUNNING' || status === 'PROCESSING' || status === 'PENDING';
    const isCompleted = status === 'COMPLETED';
    const isFailed = status === 'FAILED';
    const isCancelled = status === 'CANCELLED';

    if (statusFilter === 'RUNNING' && !isRunning) return false;
    if (statusFilter === 'COMPLETED' && !isCompleted) return false;
    if (statusFilter === 'FAILED' && !isFailed) return false;
    if (statusFilter === 'CANCELLED' && !isCancelled) return false;

    if (modeFilter !== 'ALL') {
      const jobMode = (job.mode || job.engine_mode || '').toLowerCase();
      if (jobMode !== modeFilter.toLowerCase()) return false;
    }

    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchId = job.id.toLowerCase().includes(q);
      const matchMode = (job.mode || job.engine_mode || '').toLowerCase().includes(q);
      const matchStage = (job.current_stage || '').toLowerCase().includes(q);
      if (!matchId && !matchMode && !matchStage) return false;
    }

    return true;
  });

  // Calculate statistics
  const totalJobs = jobs.length;
  const runningCount = jobs.filter(
    (j) => (j.status || '').toUpperCase() === 'RUNNING' || (j.status || '').toUpperCase() === 'PROCESSING' || (j.status || '').toUpperCase() === 'PENDING'
  ).length;
  const completedCount = jobs.filter((j) => (j.status || '').toUpperCase() === 'COMPLETED').length;
  const failedCount = jobs.filter((j) => (j.status || '').toUpperCase() === 'FAILED').length;
  const cancelledCount = jobs.filter((j) => (j.status || '').toUpperCase() === 'CANCELLED').length;

  return (
    <div className="flex-1 overflow-y-auto p-6 md:p-8 max-w-6xl mx-auto space-y-6 select-none" data-testid="jobs-dashboard">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-6">
        <div>
          <h1 className="text-2xl font-bold font-display tracking-tight text-white flex items-center gap-2.5">
            <Activity className="w-6 h-6 text-secondary" />
            <span>Reconstruction Queue & Monitor</span>
          </h1>
          <p className="text-xs text-foreground-muted mt-1">
            Real-time multi-stage pipeline observability with Celery task execution, live SSE events, and recovery.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={loadJobs}
            disabled={isLoading}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-surface border border-border text-xs text-foreground-muted hover:text-white transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Sync Queue</span>
          </button>

          <Link
            href="/"
            className="flex items-center space-x-1.5 px-3.5 py-1.5 rounded-xl bg-primary hover:bg-primary-hover text-white text-xs font-semibold shadow-glow-primary transition"
          >
            <Play className="w-3.5 h-3.5 fill-white" />
            <span>New Reconstruction</span>
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-3 text-xs text-rose-300 bg-rose-950/40 border border-rose-800 rounded-xl flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Metrics Summary Strip (Resfort / NeuroFox inspired) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono">
        <div className="bg-surface border border-border rounded-xl p-3">
          <span className="text-[10px] text-foreground-muted block uppercase tracking-wider">Active Pipelines</span>
          <div className="flex items-center justify-between mt-1">
            <span className="text-xl font-bold text-amber-400">{runningCount}</span>
            <Activity className="w-4 h-4 text-amber-400/80" />
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-3">
          <span className="text-[10px] text-foreground-muted block uppercase tracking-wider">Completed Assets</span>
          <div className="flex items-center justify-between mt-1">
            <span className="text-xl font-bold text-emerald-400">{completedCount}</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400/80" />
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-3">
          <span className="text-[10px] text-foreground-muted block uppercase tracking-wider">Total Submissions</span>
          <div className="flex items-center justify-between mt-1">
            <span className="text-xl font-bold text-white">{totalJobs}</span>
            <Layers className="w-4 h-4 text-foreground-muted" />
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-3">
          <span className="text-[10px] text-foreground-muted block uppercase tracking-wider">Compute Engine</span>
          <div className="flex items-center justify-between mt-1">
            <span className="text-xs font-bold text-secondary">CUDA / Multi-CPU</span>
            <Cpu className="w-4 h-4 text-secondary/80" />
          </div>
        </div>
      </div>

      {/* Filter and Search Toolbar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2">
        {/* Status Filter Tabs */}
        <div className="flex items-center space-x-1 overflow-x-auto p-1 bg-surface-subdued rounded-xl border border-border text-xs">
          {[
            { id: 'ALL', label: 'All Jobs', count: totalJobs },
            { id: 'RUNNING', label: 'Running', count: runningCount },
            { id: 'COMPLETED', label: 'Completed', count: completedCount },
            { id: 'FAILED', label: 'Failed', count: failedCount },
            { id: 'CANCELLED', label: 'Cancelled', count: cancelledCount },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id as StatusFilter)}
              className={`px-3 py-1.5 rounded-lg font-medium transition flex items-center space-x-1.5 whitespace-nowrap ${
                statusFilter === tab.id
                  ? 'bg-surface-elevated text-white font-semibold border border-border shadow-sm'
                  : 'text-foreground-muted hover:text-foreground'
              }`}
            >
              <span>{tab.label}</span>
              <span
                className={`text-[10px] font-mono px-1.5 py-0.2 rounded-full ${
                  statusFilter === tab.id ? 'bg-secondary/20 text-secondary' : 'bg-surface text-foreground-muted'
                }`}
              >
                {tab.count}
              </span>
            </button>
          ))}
        </div>

        {/* Search & Mode Filter */}
        <div className="flex items-center space-x-2">
          <div className="relative flex-1 sm:w-56">
            <Search className="w-3.5 h-3.5 text-foreground-muted absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search by Job ID or stage..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3 py-1.5 bg-surface border border-border rounded-xl text-xs text-foreground placeholder:text-foreground-muted focus:outline-none focus:border-secondary"
            />
          </div>

          <select
            value={modeFilter}
            onChange={(e) => setModeFilter(e.target.value)}
            className="bg-surface border border-border rounded-xl px-2.5 py-1.5 text-xs text-foreground focus:outline-none"
          >
            <option value="ALL">All Modes</option>
            <option value="photogrammetry">Photogrammetry</option>
            <option value="hybrid">Hybrid AI</option>
            <option value="video">Video-to-3D</option>
            <option value="single_image">Single Image</option>
          </select>
        </div>
      </div>

      {/* Jobs List */}
      <div className="space-y-3 pt-2">
        {filteredJobs.length === 0 ? (
          <div className="border border-dashed border-border rounded-2xl p-12 text-center text-foreground-muted text-xs space-y-3">
            <Layers className="w-8 h-8 text-foreground-muted mx-auto opacity-40" />
            <p className="text-foreground">No reconstruction jobs match the selected filter criteria.</p>
            <Link
              href="/"
              className="text-secondary hover:underline inline-block font-semibold"
            >
              Configure and launch a new reconstruction &rarr;
            </Link>
          </div>
        ) : (
          filteredJobs.map((job) => (
            <JobProgressCard
              key={job.id}
              job={job}
              projectId={projectId}
              onRefreshNeeded={loadJobs}
            />
          ))
        )}
      </div>
    </div>
  );
}
