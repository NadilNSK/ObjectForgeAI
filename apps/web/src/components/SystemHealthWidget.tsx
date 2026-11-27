'use client';

import React, { useEffect, useState } from 'react';
import { api } from '@/lib/api';

interface HealthData {
  status: string;
  version: string;
  services: {
    database?: { status: string; engine?: string; error?: string };
    redis?: { status: string; error?: string };
    storage?: { status: string; type?: string; bucket_ready?: boolean; error?: string };
  };
  system: {
    cpu?: { logical_cores: number; physical_cores: number; percent_used: number };
    memory?: { total_gb: number; available_gb: number; used_gb?: number; percent_used: number };
    gpu?: { available: boolean; device_name?: string; total_vram_mb?: number };
  };
}

export default function SystemHealthWidget() {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHealth = async () => {
    try {
      setLoading(true);
      const data = await api.getHealth();
      setHealth(data);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to reach gateway');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHealth();
    const interval = setInterval(fetchHealth, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-lg">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center space-x-2">
          <span
            className={`w-3 h-3 rounded-full ${
              health?.status === 'ok'
                ? 'bg-emerald-500 animate-pulse'
                : health?.status === 'degraded'
                ? 'bg-amber-500'
                : 'bg-rose-500'
            }`}
          />
          <h3 className="font-semibold text-sm tracking-wide text-slate-200">
            SYSTEM STATUS
          </h3>
        </div>
        <button
          onClick={fetchHealth}
          disabled={loading}
          className="text-xs text-slate-400 hover:text-slate-200 transition px-2 py-1 bg-slate-800 rounded"
        >
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {error ? (
        <div className="text-xs text-rose-400 bg-rose-950/30 border border-rose-900/50 rounded p-2.5">
          Backend connection error: {error}
        </div>
      ) : health ? (
        <div className="space-y-3 text-xs">
          {/* Services Grid */}
          <div className="grid grid-cols-3 gap-2">
            <div className="bg-slate-800/60 p-2.5 rounded-lg border border-slate-700/50">
              <div className="text-slate-400 text-[10px] uppercase font-bold">PostgreSQL</div>
              <div className="font-medium text-slate-200 flex items-center gap-1 mt-1">
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    health.services.database?.status === 'healthy' ? 'bg-emerald-400' : 'bg-rose-400'
                  }`}
                />
                {health.services.database?.status || 'unknown'}
              </div>
            </div>

            <div className="bg-slate-800/60 p-2.5 rounded-lg border border-slate-700/50">
              <div className="text-slate-400 text-[10px] uppercase font-bold">Redis Queue</div>
              <div className="font-medium text-slate-200 flex items-center gap-1 mt-1">
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    health.services.redis?.status === 'healthy' ? 'bg-emerald-400' : 'bg-rose-400'
                  }`}
                />
                {health.services.redis?.status || 'unknown'}
              </div>
            </div>

            <div className="bg-slate-800/60 p-2.5 rounded-lg border border-slate-700/50">
              <div className="text-slate-400 text-[10px] uppercase font-bold">MinIO S3</div>
              <div className="font-medium text-slate-200 flex items-center gap-1 mt-1">
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    health.services.storage?.status === 'healthy' ? 'bg-emerald-400' : 'bg-rose-400'
                  }`}
                />
                {health.services.storage?.status || 'unknown'}
              </div>
            </div>
          </div>

          {/* Telemetry info */}
          <div className="bg-slate-800/40 p-2.5 rounded-lg border border-slate-800 text-[11px] text-slate-300 flex justify-between">
            <span>
              CPU: {health.system.cpu?.logical_cores} cores ({health.system.cpu?.percent_used}%)
            </span>
            <span>
              RAM: {health.system.memory?.used_gb || 0}GB / {health.system.memory?.total_gb || 0}GB
            </span>
            <span>
              Device: {health.system.gpu?.available ? health.system.gpu.device_name : 'CPU Engine'}
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
