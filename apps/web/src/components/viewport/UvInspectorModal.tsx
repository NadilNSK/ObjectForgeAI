'use client';

import React, { useEffect, useRef } from 'react';
import { X, ZoomIn, ZoomOut, Maximize2, Download } from 'lucide-react';
import * as THREE from 'three';

interface UvInspectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  mesh?: THREE.Mesh | null;
  textureCanvas?: HTMLCanvasElement | null;
}

export default function UvInspectorModal({
  isOpen,
  onClose,
  mesh,
  textureCanvas,
}: UvInspectorModalProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!isOpen || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;

    // Clear background
    ctx.fillStyle = '#18181B';
    ctx.fillRect(0, 0, width, height);

    // Draw active texture background if available
    if (textureCanvas) {
      ctx.drawImage(textureCanvas, 0, 0, width, height);
      // Dark overlay for UV readability
      ctx.fillStyle = 'rgba(24, 24, 27, 0.45)';
      ctx.fillRect(0, 0, width, height);
    } else {
      // Draw UV checkerboard grid
      const gridSize = 32;
      for (let x = 0; x < width; x += gridSize) {
        for (let y = 0; y < height; y += gridSize) {
          if (((x / gridSize) + (y / gridSize)) % 2 === 0) {
            ctx.fillStyle = '#27272A';
            ctx.fillRect(x, y, gridSize, gridSize);
          }
        }
      }
    }

    // Draw UV layout wireframe if mesh has UV coordinates
    if (mesh && mesh.geometry && mesh.geometry.attributes.uv) {
      const uvAttr = mesh.geometry.attributes.uv;
      const indexAttr = mesh.geometry.index;

      ctx.strokeStyle = '#06B6D4'; // Cyan UV wireframe
      ctx.lineWidth = 1.0;

      const drawTriangle = (i1: number, i2: number, i3: number) => {
        const u1 = uvAttr.getX(i1) * width;
        const v1 = (1 - uvAttr.getY(i1)) * height;
        const u2 = uvAttr.getX(i2) * width;
        const v2 = (1 - uvAttr.getY(i2)) * height;
        const u3 = uvAttr.getX(i3) * width;
        const v3 = (1 - uvAttr.getY(i3)) * height;

        ctx.beginPath();
        ctx.moveTo(u1, v1);
        ctx.lineTo(u2, v2);
        ctx.lineTo(u3, v3);
        ctx.closePath();
        ctx.stroke();
      };

      if (indexAttr) {
        const count = indexAttr.count;
        for (let i = 0; i < count; i += 3) {
          drawTriangle(indexAttr.getX(i), indexAttr.getX(i + 1), indexAttr.getX(i + 2));
        }
      } else {
        const count = uvAttr.count;
        for (let i = 0; i < count; i += 3) {
          drawTriangle(i, i + 1, i + 2);
        }
      }
    } else {
      // Procedural synthetic UV islands if no explicit UV
      ctx.strokeStyle = '#7C3AED';
      ctx.lineWidth = 1.5;
      for (let i = 0; i < 8; i++) {
        const cx = (i % 4) * 120 + 80;
        const cy = Math.floor(i / 4) * 200 + 120;
        ctx.beginPath();
        ctx.arc(cx, cy, 45, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
  }, [isOpen, mesh, textureCanvas]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 select-none"
      data-testid="uv-inspector-modal"
    >
      <div className="bg-surface border border-border rounded-2xl w-full max-w-xl shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-border bg-surface-subdued/40">
          <div className="flex items-center space-x-2">
            <span className="w-2.5 h-2.5 rounded-full bg-secondary" />
            <h3 className="text-sm font-semibold text-white">2D UV Island Inspector</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
            aria-label="Close UV Inspector"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-4 flex flex-col items-center">
          <div className="relative border border-border rounded-xl overflow-hidden bg-background shadow-inner">
            <canvas
              ref={canvasRef}
              width={512}
              height={512}
              className="w-[420px] h-[420px] block"
            />
            <div className="absolute top-2 left-2 px-2 py-1 bg-surface/80 backdrop-blur rounded text-[10px] font-mono text-secondary">
              UV Space [0, 1] &times; [0, 1]
            </div>
          </div>
          <p className="text-[11px] text-foreground-muted mt-3 text-center">
            Inspect unwrapped parameterization, texture seam alignment, and texel density distribution.
          </p>
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-border bg-surface-subdued/20 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-surface-elevated hover:bg-border text-white text-xs font-medium rounded-lg transition"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
