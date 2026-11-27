'use client';

import React, { useState, useEffect, useRef } from 'react';
import {
  X,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCcw,
  Sliders,
  Camera,
  Layers,
  Sparkles,
  AlertTriangle,
  CheckCircle2,
  Trash2,
  ShieldCheck,
  Tag,
  Crosshair,
  RefreshCw,
  Video,
  Play,
  Pause,
  ChevronRight,
  Info,
} from 'lucide-react';
import {
  apiClient,
  EvidenceItem,
  EvidenceMetadataFull,
} from '@/lib/api-client';
import { formatBytes } from '@/lib/utils';

interface EvidenceInspectionModalProps {
  projectId: string;
  evidenceItem: EvidenceItem | null;
  isOpen: boolean;
  onClose: () => void;
  onItemUpdated?: () => void;
  onRetakeRequested?: (item: EvidenceItem) => void;
}

export default function EvidenceInspectionModal({
  projectId,
  evidenceItem,
  isOpen,
  onClose,
  onItemUpdated,
  onRetakeRequested,
}: EvidenceInspectionModalProps) {
  const [activeTab, setActiveTab] = useState<'quality' | 'camera' | 'target' | 'mask'>('quality');
  const [metadataFull, setMetadataFull] = useState<EvidenceMetadataFull | null>(null);
  const [isLoadingMeta, setIsLoadingMeta] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Deep Zoom & Pan State
  const [zoomLevel, setZoomLevel] = useState(1);
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [panStart, setPanStart] = useState({ x: 0, y: 0 });

  // Overlays
  const [showBBox, setShowBBox] = useState(true);
  const [showMask, setShowMask] = useState(false);

  // Target Editing State
  const [targetLabel, setTargetLabel] = useState('');
  const [targetCategory, setTargetCategory] = useState('TOOLS');
  const [targetBBox, setTargetBBox] = useState<number[]>([0.1, 0.1, 0.9, 0.9]);
  const [targetNotes, setTargetNotes] = useState('');
  const [isSavingTarget, setIsSavingTarget] = useState(false);

  // Mask Editing State
  const [maskAction, setMaskAction] = useState<'invert' | 'erode' | 'dilate' | 'clear'>('invert');
  const [kernelSize, setKernelSize] = useState(5);
  const [isEditingMask, setIsEditingMask] = useState(false);

  // Video State
  const [isPlayingVideo, setIsPlayingVideo] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);

  // Reset zoom & pan on open or item change
  useEffect(() => {
    setZoomLevel(1);
    setPanOffset({ x: 0, y: 0 });
    setStatusMessage(null);
  }, [evidenceItem?.id, isOpen]);

  // Load detailed metadata
  useEffect(() => {
    if (!isOpen || !evidenceItem) {
      setMetadataFull(null);
      return;
    }

    setIsLoadingMeta(true);
    apiClient
      .getEvidenceMetadata(projectId, evidenceItem.id)
      .then((data) => {
        setMetadataFull(data);
        if (data.user_target) {
          setTargetLabel(data.user_target.label || '');
          setTargetCategory(data.user_target.category || 'TOOLS');
          setTargetBBox(data.user_target.bbox || [0.1, 0.1, 0.9, 0.9]);
          setTargetNotes(data.user_target.notes || '');
        } else {
          setTargetLabel(data.filename.split('.')[0] || 'physical_object');
          setTargetCategory('TOOLS');
          setTargetBBox([0.15, 0.15, 0.85, 0.85]);
        }
      })
      .catch(() => {
        // Fallback to item metadata_json
        const meta = evidenceItem.metadata_json || {};
        setMetadataFull({
          evidence_id: evidenceItem.id,
          project_id: projectId,
          filename: evidenceItem.filename || evidenceItem.file_name || 'evidence',
          file_type: evidenceItem.file_type,
          file_size_bytes: evidenceItem.file_size_bytes || evidenceItem.file_size || 0,
          checksum_sha256: evidenceItem.checksum_sha256 || evidenceItem.checksum || '',
          download_url: evidenceItem.download_url,
          metadata: meta,
          exif: meta.exif,
          camera_intrinsics: meta.camera_intrinsics,
          quality: meta.quality,
          user_target: meta.user_target,
        });
      })
      .finally(() => setIsLoadingMeta(false));
  }, [projectId, evidenceItem?.id, isOpen]);

  if (!isOpen || !evidenceItem) return null;

  const isVideo =
    evidenceItem.file_type === 'video' ||
    (evidenceItem.filename || evidenceItem.file_name || '').endsWith('.mp4');

  const downloadUrl =
    metadataFull?.download_url ||
    evidenceItem.download_url ||
    apiClient.getApiBaseUrl() + `/api/v1/storage/download/objectforge-evidence/${evidenceItem.storage_path}`;

  // Zoom controls
  const handleZoomIn = () => setZoomLevel((z) => Math.min(z * 1.3, 8));
  const handleZoomOut = () => setZoomLevel((z) => Math.max(z / 1.3, 0.5));
  const handleResetZoom = () => {
    setZoomLevel(1);
    setPanOffset({ x: 0, y: 0 });
  };

  // Pan controls
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return;
    setIsPanning(true);
    setPanStart({ x: e.clientX - panOffset.x, y: e.clientY - panOffset.y });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isPanning) return;
    setPanOffset({
      x: e.clientX - panStart.x,
      y: e.clientY - panStart.y,
    });
  };

  const handleMouseUp = () => setIsPanning(false);

  // Target Update
  const handleSaveTarget = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingTarget(true);
    setStatusMessage(null);
    try {
      await apiClient.updateTargetObject(projectId, evidenceItem.id, {
        label: targetLabel.trim() || 'physical_object',
        category: targetCategory,
        bbox: targetBBox,
        notes: targetNotes.trim() || undefined,
      });
      setStatusMessage('Target boundaries and classification confirmed.');
      if (onItemUpdated) onItemUpdated();
    } catch (err: any) {
      setStatusMessage(`Error updating target: ${err.message}`);
    } finally {
      setIsSavingTarget(false);
    }
  };

  // Mask Edit
  const handleApplyMaskEdit = async (action: 'invert' | 'erode' | 'dilate' | 'clear') => {
    setIsEditingMask(true);
    setStatusMessage(null);
    try {
      const res = await apiClient.editEvidenceMask(projectId, evidenceItem.id, action, kernelSize);
      setStatusMessage(res.message);
      setShowMask(true);
      if (onItemUpdated) onItemUpdated();
    } catch (err: any) {
      setStatusMessage(`Mask edit failed: ${err.message}`);
    } finally {
      setIsEditingMask(false);
    }
  };

  const quality = metadataFull?.quality || evidenceItem.metadata_json?.quality;
  const exif = metadataFull?.exif || evidenceItem.metadata_json?.exif;
  const intrinsics = metadataFull?.camera_intrinsics || evidenceItem.metadata_json?.camera_intrinsics;

  return (
    <div
      data-testid="evidence-inspection-modal"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-fade-in select-none"
    >
      <div className="bg-surface border border-border w-full max-w-6xl h-[90vh] rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        {/* Top Header */}
        <div className="px-6 py-4 border-b border-border bg-surface-subdued/80 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-primary/20 text-primary-light rounded-xl border border-primary/30">
              <Crosshair className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-base font-bold font-display text-white truncate max-w-md">
                  {evidenceItem.filename || evidenceItem.file_name}
                </h2>
                <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-surface border border-border text-foreground-muted">
                  {evidenceItem.file_type.toUpperCase()}
                </span>
                {quality?.needs_retake && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center gap-1">
                    <AlertTriangle className="w-3 h-3" /> Retake Suggested
                  </span>
                )}
              </div>
              <p className="text-xs text-foreground-muted font-mono mt-0.5">
                {formatBytes(evidenceItem.file_size_bytes || evidenceItem.file_size || 0)} • ID:{' '}
                {evidenceItem.id.substring(0, 8)}...
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-3">
            {quality?.needs_retake && onRetakeRequested && (
              <button
                type="button"
                onClick={() => {
                  onRetakeRequested(evidenceItem);
                  onClose();
                }}
                className="px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 text-xs font-semibold flex items-center gap-1.5 transition"
              >
                <Camera className="w-3.5 h-3.5" />
                <span>Retake View</span>
              </button>
            )}
            <button
              onClick={onClose}
              className="p-1.5 text-foreground-muted hover:text-white rounded-lg hover:bg-surface-elevated transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Modal Main Content: Left Viewport (Zoom/Pan) + Right Inspector Tabs */}
        <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
          {/* Left: Deep Zoom & Pan Viewport */}
          <div className="flex-1 relative bg-black/95 flex flex-col items-center justify-center overflow-hidden border-r border-border">
            {/* Viewport Floating Toolbar */}
            <div className="absolute top-4 left-4 z-20 flex items-center space-x-1.5 bg-surface/90 backdrop-blur-md px-2 py-1.5 rounded-xl border border-border shadow-lg">
              <button
                type="button"
                onClick={handleZoomIn}
                title="Zoom In (+)"
                className="p-1.5 rounded text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
              >
                <ZoomIn className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleZoomOut}
                title="Zoom Out (-)"
                className="p-1.5 rounded text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleResetZoom}
                title="Reset View"
                className="p-1.5 rounded text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
              <div className="h-4 w-px bg-border mx-1" />
              <span className="text-[11px] font-mono text-foreground-muted px-1.5">
                {Math.round(zoomLevel * 100)}%
              </span>
              <div className="h-4 w-px bg-border mx-1" />
              <button
                type="button"
                onClick={() => setShowBBox(!showBBox)}
                className={`px-2 py-1 rounded text-[11px] font-medium transition ${
                  showBBox ? 'bg-primary/20 text-primary-light border border-primary/30' : 'text-foreground-muted hover:text-white'
                }`}
              >
                BBox
              </button>
              <button
                type="button"
                onClick={() => setShowMask(!showMask)}
                className={`px-2 py-1 rounded text-[11px] font-medium transition ${
                  showMask ? 'bg-secondary/20 text-secondary border border-secondary/30' : 'text-foreground-muted hover:text-white'
                }`}
              >
                Mask
              </button>
            </div>

            {/* Viewport Canvas Area */}
            <div
              className={`w-full h-full flex items-center justify-center overflow-hidden ${
                isPanning ? 'cursor-grabbing' : 'cursor-grab'
              }`}
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseUp}
            >
              {isVideo ? (
                <div className="relative max-w-full max-h-full flex flex-col items-center">
                  <video
                    ref={videoRef}
                    src={downloadUrl}
                    controls
                    className="max-h-[70vh] rounded-lg shadow-2xl object-contain border border-border"
                    onPlay={() => setIsPlayingVideo(true)}
                    onPause={() => setIsPlayingVideo(false)}
                  />
                </div>
              ) : (
                <div
                  className="relative select-none transition-transform duration-75"
                  style={{
                    transform: `translate(${panOffset.x}px, ${panOffset.y}px) scale(${zoomLevel})`,
                    transformOrigin: 'center center',
                  }}
                >
                  {/* Base Image */}
                  <img
                    src={downloadUrl}
                    alt={evidenceItem.filename || 'Evidence inspection image'}
                    className="max-h-[75vh] max-w-[80vw] object-contain rounded-lg shadow-2xl pointer-events-none"
                    draggable={false}
                  />

                  {/* 2D Bounding Box Overlay */}
                  {showBBox && targetBBox && targetBBox.length === 4 && (
                    <div
                      className="absolute border-2 border-primary shadow-[0_0_12px_rgba(124,58,237,0.6)] rounded pointer-events-none"
                      style={{
                        top: `${targetBBox[1] * 100}%`,
                        left: `${targetBBox[0] * 100}%`,
                        width: `${(targetBBox[2] - targetBBox[0]) * 100}%`,
                        height: `${(targetBBox[3] - targetBBox[1]) * 100}%`,
                      }}
                    >
                      <span className="absolute -top-6 left-0 bg-primary text-white text-[10px] font-mono font-bold px-1.5 py-0.5 rounded shadow">
                        {targetLabel || 'Target'}
                      </span>
                    </div>
                  )}

                  {/* Mask Overlay simulation */}
                  {showMask && (
                    <div className="absolute inset-0 bg-secondary/25 mix-blend-screen pointer-events-none rounded-lg border border-secondary" />
                  )}
                </div>
              )}
            </div>

            {/* Bottom Viewport Hint */}
            <div className="absolute bottom-3 left-4 text-[10px] text-foreground-muted flex items-center space-x-2 bg-surface/75 px-3 py-1 rounded-full border border-border pointer-events-none">
              <Info className="w-3 h-3 text-secondary" />
              <span>Click &amp; drag to pan. Use top controls to zoom or toggle overlays.</span>
            </div>
          </div>

          {/* Right: Inspection Inspector Tabs */}
          <div className="w-full md:w-96 flex flex-col bg-surface border-t md:border-t-0 md:border-l border-border overflow-hidden">
            {/* Tabs Header */}
            <div className="grid grid-cols-4 border-b border-border bg-surface-subdued text-xs font-semibold">
              <button
                type="button"
                data-tab="quality"
                onClick={() => setActiveTab('quality')}
                className={`py-3 text-center border-b-2 transition ${
                  activeTab === 'quality'
                    ? 'border-primary text-primary-light bg-surface'
                    : 'border-transparent text-foreground-muted hover:text-white'
                }`}
              >
                Quality
              </button>
              <button
                type="button"
                data-tab="camera"
                onClick={() => setActiveTab('camera')}
                className={`py-3 text-center border-b-2 transition ${
                  activeTab === 'camera'
                    ? 'border-primary text-primary-light bg-surface'
                    : 'border-transparent text-foreground-muted hover:text-white'
                }`}
              >
                Camera
              </button>
              <button
                type="button"
                data-tab="target"
                onClick={() => setActiveTab('target')}
                className={`py-3 text-center border-b-2 transition ${
                  activeTab === 'target'
                    ? 'border-primary text-primary-light bg-surface'
                    : 'border-transparent text-foreground-muted hover:text-white'
                }`}
              >
                Target
              </button>
              <button
                type="button"
                data-tab="mask"
                onClick={() => setActiveTab('mask')}
                className={`py-3 text-center border-b-2 transition ${
                  activeTab === 'mask'
                    ? 'border-primary text-primary-light bg-surface'
                    : 'border-transparent text-foreground-muted hover:text-white'
                }`}
              >
                Mask
              </button>
            </div>

            {/* Tab Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {statusMessage && (
                <div className="p-3 bg-primary/10 border border-primary/30 rounded-xl text-xs text-primary-light">
                  {statusMessage}
                </div>
              )}

              {/* TAB 1: QUALITY & PHOTOMETRICS */}
              {activeTab === 'quality' && (
                <div className="space-y-4">
                  <h3 className="text-xs font-bold font-display uppercase tracking-wider text-foreground-muted">
                    Photometric Quality Diagnostics
                  </h3>

                  {/* Sharpness Card */}
                  <div className="p-3.5 bg-surface-subdued rounded-xl border border-border space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-foreground-muted">Sharpness (Laplacian Var)</span>
                      <span className="text-xs font-mono font-bold text-white">
                        {quality?.sharpness_laplacian_var !== undefined
                          ? `${quality.sharpness_laplacian_var.toFixed(1)} σ²`
                          : 'Pending analysis'}
                      </span>
                    </div>
                    <div className="w-full bg-border h-2 rounded-full overflow-hidden">
                      <div
                        className={`h-full ${
                          (quality?.sharpness_laplacian_var ?? 100) >= 80 ? 'bg-secondary' : 'bg-amber-400'
                        }`}
                        style={{
                          width: `${Math.min(100, Math.max(10, ((quality?.sharpness_laplacian_var ?? 80) / 300) * 100))}%`,
                        }}
                      />
                    </div>
                  </div>

                  {/* Exposure Card */}
                  <div className="p-3.5 bg-surface-subdued rounded-xl border border-border space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-foreground-muted">Mean Brightness</span>
                      <span className="text-xs font-mono font-bold text-white">
                        {quality?.mean_brightness !== undefined
                          ? `${quality.mean_brightness.toFixed(1)} / 255`
                          : 'Pending'}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-[10px] text-foreground-muted pt-1">
                      <div className="bg-surface p-2 rounded border border-border">
                        <span>Shadow Clipping:</span>{' '}
                        <span className="font-mono text-white">
                          {quality?.shadow_clipping_ratio !== undefined
                            ? `${(quality.shadow_clipping_ratio * 100).toFixed(1)}%`
                            : '0%'}
                        </span>
                      </div>
                      <div className="bg-surface p-2 rounded border border-border">
                        <span>Highlight Clipping:</span>{' '}
                        <span className="font-mono text-white">
                          {quality?.highlight_clipping_ratio !== undefined
                            ? `${(quality.highlight_clipping_ratio * 100).toFixed(1)}%`
                            : '0%'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Perceptual Hash */}
                  <div className="p-3.5 bg-surface-subdued rounded-xl border border-border">
                    <span className="text-[11px] text-foreground-muted block mb-1">
                      Perceptual Hash (64-bit dHash):
                    </span>
                    <span className="font-mono text-xs text-primary-light break-all bg-surface p-2 rounded block border border-border">
                      {quality?.perceptual_hash_dhash || '0000000000000000'}
                    </span>
                  </div>

                  {/* Retake Reasons */}
                  {quality?.retake_reasons && quality.retake_reasons.length > 0 && (
                    <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl space-y-1.5">
                      <span className="text-xs font-semibold text-amber-300 flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5" /> Retake Recommended
                      </span>
                      <ul className="text-[11px] text-amber-200/90 list-disc list-inside space-y-0.5">
                        {quality.retake_reasons.map((r: string, idx: number) => (
                          <li key={idx}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              {/* TAB 2: CAMERA & INTRINSICS */}
              {activeTab === 'camera' && (
                <div className="space-y-4">
                  <h3 className="text-xs font-bold font-display uppercase tracking-wider text-foreground-muted">
                    Camera &amp; EXIF Metadata
                  </h3>

                  {/* EXIF Table */}
                  <div className="p-3 bg-surface-subdued rounded-xl border border-border space-y-2 text-xs">
                    <div className="flex justify-between py-1 border-b border-border/50">
                      <span className="text-foreground-muted">Make / Model</span>
                      <span className="font-semibold text-white font-mono">
                        {exif?.Make || 'Unknown'} {exif?.Model || ''}
                      </span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-border/50">
                      <span className="text-foreground-muted">Focal Length (35mm)</span>
                      <span className="font-semibold text-white font-mono">
                        {exif?.FocalLengthIn35mmFilm ? `${exif.FocalLengthIn35mmFilm} mm` : 'Estimated'}
                      </span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-border/50">
                      <span className="text-foreground-muted">Aperture / ISO</span>
                      <span className="font-semibold text-white font-mono">
                        {exif?.FNumber ? `f/${exif.FNumber}` : 'Auto'} / ISO {exif?.ISO || 'Auto'}
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-foreground-muted">Shutter Speed</span>
                      <span className="font-semibold text-white font-mono">
                        {exif?.ExposureTime ? `${exif.ExposureTime}s` : 'Auto'}
                      </span>
                    </div>
                  </div>

                  {/* Intrinsics Matrix */}
                  <h3 className="text-xs font-bold font-display uppercase tracking-wider text-foreground-muted pt-2">
                    Estimated Intrinsics Matrix (K)
                  </h3>
                  <div className="p-3.5 bg-surface-subdued rounded-xl border border-border space-y-2 text-xs">
                    <div className="flex justify-between">
                      <span className="text-foreground-muted">Focal Length (fx, fy)</span>
                      <span className="font-mono text-secondary">
                        {intrinsics ? `${intrinsics.fx_px.toFixed(1)} px, ${intrinsics.fy_px.toFixed(1)} px` : 'N/A'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-foreground-muted">Principal Point (cx, cy)</span>
                      <span className="font-mono text-secondary">
                        {intrinsics ? `${intrinsics.cx_px.toFixed(1)} px, ${intrinsics.cy_px.toFixed(1)} px` : 'N/A'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-foreground-muted">Field of View (FOV)</span>
                      <span className="font-mono text-white font-semibold">
                        {intrinsics ? `${intrinsics.fov_degrees.toFixed(1)}°` : '60.0°'}
                      </span>
                    </div>
                    <div className="flex justify-between text-[11px] pt-1 border-t border-border/50">
                      <span className="text-foreground-muted">Calibration Source</span>
                      <span className="font-mono text-foreground-muted">
                        {intrinsics?.source || 'standard_pinhole_prior'}
                      </span>
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 3: TARGET BOUNDARY CORRECTION */}
              {activeTab === 'target' && (
                <form onSubmit={handleSaveTarget} className="space-y-4">
                  <h3 className="text-xs font-bold font-display uppercase tracking-wider text-foreground-muted">
                    Target Object Localization
                  </h3>
                  <p className="text-[11px] text-foreground-muted">
                    Confirm or adjust the target bounding box and semantic category to isolate the reconstruction focus.
                  </p>

                  <div className="space-y-3">
                    <div>
                      <label className="text-xs font-semibold text-foreground-muted block mb-1">
                        Object Label
                      </label>
                      <input
                        type="text"
                        value={targetLabel}
                        onChange={(e) => setTargetLabel(e.target.value)}
                        placeholder="e.g. Ceramic Mug, Engine Part"
                        className="w-full px-3 py-2 bg-surface-subdued border border-border rounded-xl text-white text-xs focus:outline-none focus:border-primary font-mono"
                      />
                    </div>

                    <div>
                      <label className="text-xs font-semibold text-foreground-muted block mb-1">
                        Category Classification
                      </label>
                      <select
                        value={targetCategory}
                        onChange={(e) => setTargetCategory(e.target.value)}
                        className="w-full px-3 py-2 bg-surface-subdued border border-border rounded-xl text-white text-xs focus:outline-none focus:border-primary font-mono"
                      >
                        <option value="TOOLS">Tools &amp; Hardware</option>
                        <option value="CERAMICS">Ceramics &amp; Tableware</option>
                        <option value="ELECTRONICS">Consumer Electronics</option>
                        <option value="VEHICLES">Vehicles &amp; Automotive</option>
                        <option value="ORGANIC">Organic &amp; Botanical</option>
                        <option value="FURNITURE">Furniture &amp; Home</option>
                      </select>
                    </div>

                    <div>
                      <label className="text-xs font-semibold text-foreground-muted block mb-1">
                        Bounding Box (Normalized [ymin, xmin, ymax, xmax])
                      </label>
                      <div className="grid grid-cols-4 gap-2">
                        {['ymin', 'xmin', 'ymax', 'xmax'].map((coord, idx) => (
                          <div key={coord} className="space-y-1">
                            <span className="text-[10px] text-foreground-muted font-mono uppercase block text-center">
                              {coord}
                            </span>
                            <input
                              type="number"
                              step="0.05"
                              min="0"
                              max="1"
                              value={targetBBox[idx] ?? 0.1}
                              onChange={(e) => {
                                const val = parseFloat(e.target.value) || 0;
                                const newBox = [...targetBBox];
                                newBox[idx] = Math.max(0, Math.min(1, val));
                                setTargetBBox(newBox);
                              }}
                              className="w-full px-1.5 py-1 text-center bg-surface-subdued border border-border rounded-lg text-white font-mono text-xs focus:border-primary"
                            />
                          </div>
                        ))}
                      </div>
                    </div>

                    <div>
                      <label className="text-xs font-semibold text-foreground-muted block mb-1">
                        Reconstruction Notes
                      </label>
                      <textarea
                        rows={2}
                        value={targetNotes}
                        onChange={(e) => setTargetNotes(e.target.value)}
                        placeholder="e.g. Preserve thin handle geometry, ignore turntable background"
                        className="w-full px-3 py-2 bg-surface-subdued border border-border rounded-xl text-white text-xs focus:outline-none focus:border-primary font-mono resize-none"
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={isSavingTarget}
                    className="w-full py-2.5 rounded-xl font-semibold bg-primary hover:bg-primary-hover text-white shadow-glow-primary transition flex items-center justify-center space-x-2 disabled:opacity-50 text-xs"
                  >
                    {isSavingTarget ? (
                      <>
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                        <span>Saving Target...</span>
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>Confirm Target Boundaries</span>
                      </>
                    )}
                  </button>
                </form>
              )}

              {/* TAB 4: MASK INSPECTION & EDITING */}
              {activeTab === 'mask' && (
                <div className="space-y-4">
                  <h3 className="text-xs font-bold font-display uppercase tracking-wider text-foreground-muted">
                    Interactive Mask Refinement
                  </h3>
                  <p className="text-[11px] text-foreground-muted">
                    Refine foreground object segmentation. Changes update the photogrammetric masking layer without altering raw photographic evidence.
                  </p>

                  <div className="space-y-3">
                    <label className="text-xs font-semibold text-foreground-muted block">
                      Morphological Operations
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        disabled={isEditingMask}
                        onClick={() => handleApplyMaskEdit('invert')}
                        className="py-2 px-3 rounded-xl bg-surface-subdued hover:bg-surface border border-border text-xs font-semibold text-white transition disabled:opacity-50 flex items-center justify-center gap-1.5"
                      >
                        <span>Invert Mask</span>
                      </button>
                      <button
                        type="button"
                        disabled={isEditingMask}
                        onClick={() => handleApplyMaskEdit('erode')}
                        className="py-2 px-3 rounded-xl bg-surface-subdued hover:bg-surface border border-border text-xs font-semibold text-white transition disabled:opacity-50 flex items-center justify-center gap-1.5"
                      >
                        <span>Erode Edges</span>
                      </button>
                      <button
                        type="button"
                        disabled={isEditingMask}
                        onClick={() => handleApplyMaskEdit('dilate')}
                        className="py-2 px-3 rounded-xl bg-surface-subdued hover:bg-surface border border-border text-xs font-semibold text-white transition disabled:opacity-50 flex items-center justify-center gap-1.5"
                      >
                        <span>Dilate Edges</span>
                      </button>
                      <button
                        type="button"
                        disabled={isEditingMask}
                        onClick={() => handleApplyMaskEdit('clear')}
                        className="py-2 px-3 rounded-xl bg-surface-subdued hover:bg-surface border border-border text-xs font-semibold text-amber-300 transition disabled:opacity-50 flex items-center justify-center gap-1.5"
                      >
                        <span>Clear Mask</span>
                      </button>
                    </div>

                    <div className="pt-2">
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-foreground-muted">Morphology Kernel Size</span>
                        <span className="font-mono text-white">{kernelSize} px</span>
                      </div>
                      <input
                        type="range"
                        min="3"
                        max="15"
                        step="2"
                        value={kernelSize}
                        onChange={(e) => setKernelSize(parseInt(e.target.value))}
                        className="w-full accent-primary cursor-pointer"
                      />
                    </div>
                  </div>

                  <div className="p-3 bg-surface-subdued rounded-xl border border-border text-[11px] text-foreground-muted space-y-1">
                    <span className="text-white font-semibold block">Provenance Safeguard:</span>
                    <span>
                      Raw evidence images remain immutable in S3. Edited masks are stored as separate derivative layers.
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
