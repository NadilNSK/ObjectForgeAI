'use client';

import React from 'react';

interface ViewportPlaceholderProps {
  modelName?: string;
  polygonCount?: number;
}

export default function ViewportPlaceholder({
  modelName = 'Empty Stage',
  polygonCount = 0,
}: ViewportPlaceholderProps) {
  return (
    <div className="relative w-full h-[480px] bg-slate-950 border border-slate-800 rounded-2xl overflow-hidden flex flex-col items-center justify-center select-none shadow-2xl">
      {/* Blueprint Grid Background */}
      <div
        className="absolute inset-0 opacity-20 pointer-events-none"
        style={{
          backgroundImage: `
            linear-gradient(to right, #334155 1px, transparent 1px),
            linear-gradient(to bottom, #334155 1px, transparent 1px)
          `,
          backgroundSize: '32px 32px',
        }}
      />

      {/* Radial lighting vignette */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_20%,#020617_90%)] pointer-events-none" />

      {/* 3D Viewport Controls Overlay */}
      <div className="absolute top-4 left-4 z-10 flex items-center space-x-2 bg-slate-900/80 backdrop-blur border border-slate-800 px-3 py-1.5 rounded-lg text-xs text-slate-300">
        <span className="w-2 h-2 rounded-full bg-cyan-400" />
        <span className="font-mono font-medium">{modelName}</span>
        <span className="text-slate-500">|</span>
        <span className="text-slate-400 font-mono">{polygonCount.toLocaleString()} Polys</span>
      </div>

      <div className="absolute top-4 right-4 z-10 flex space-x-1.5 bg-slate-900/80 backdrop-blur border border-slate-800 p-1 rounded-lg text-xs">
        <button className="px-2.5 py-1 text-slate-300 hover:text-white hover:bg-slate-800 rounded transition font-medium">
          Perspective
        </button>
        <button className="px-2.5 py-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded transition font-medium">
          Wireframe
        </button>
        <button className="px-2.5 py-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded transition font-medium">
          Provenance
        </button>
      </div>

      {/* Center 3D Wireframe Cube Placeholder */}
      <div className="relative z-10 flex flex-col items-center">
        <div className="w-28 h-28 border-2 border-cyan-500/40 rounded-xl relative flex items-center justify-center animate-pulse shadow-[0_0_40px_rgba(6,182,212,0.15)]">
          <div className="w-16 h-16 border border-dashed border-cyan-400/60 rounded-lg flex items-center justify-center">
            <div className="w-4 h-4 bg-cyan-400/80 rounded" />
          </div>
        </div>
        <p className="mt-5 text-sm font-medium text-slate-300 tracking-wide">
          Three.js Interactive 3D Viewport
        </p>
        <p className="text-xs text-slate-500 mt-1">
          Stage ready for Phase 04 asset rendering & orbit controls
        </p>
      </div>

      {/* Bottom Axis Indicator */}
      <div className="absolute bottom-4 left-4 z-10 flex items-center space-x-3 text-[11px] font-mono text-slate-500">
        <span className="text-rose-400">X: 0.00</span>
        <span className="text-emerald-400">Y: 0.00</span>
        <span className="text-sky-400">Z: 0.00</span>
      </div>
    </div>
  );
}
