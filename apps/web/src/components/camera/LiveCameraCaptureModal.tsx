'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Camera,
  Video,
  X,
  RefreshCw,
  SwitchCamera,
  CheckCircle2,
  AlertTriangle,
  Play,
  Square,
  Sparkles,
  Compass,
  Trash2,
  Eye,
  Sliders,
  Upload,
  ArrowRight,
  ShieldAlert,
  Zap,
} from 'lucide-react';
import { useCameraStream } from '@/hooks/useCameraStream';
import { analyzeCanvasFrame, calculateHammingDistance, FrameQualityMetrics } from '@/lib/camera-analyzer';
import { apiClient } from '@/lib/api-client';

interface LiveCameraCaptureModalProps {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
  onEvidenceSubmitted?: () => void;
}

interface CapturedKeyframe {
  id: string;
  blob: Blob;
  dataUrl: string;
  sharpness: number;
  exposure: number;
  timestamp: number;
  dHash: string;
}

export default function LiveCameraCaptureModal({
  projectId,
  isOpen,
  onClose,
  onEvidenceSubmitted,
}: LiveCameraCaptureModalProps) {
  const {
    videoRef,
    isStreaming,
    isLoading,
    permissionStatus,
    error: streamError,
    devices,
    facingMode,
    startCamera,
    stopCamera,
    switchFacingMode,
    switchDevice,
    captureSnapshot,
    isRecording,
    recordingDuration,
    startRecording,
    stopRecording,
  } = useCameraStream();

  // Mode: 'keyframes' (Photos) or 'video' (Turntable video)
  const [captureMode, setCaptureMode] = useState<'keyframes' | 'video'>('keyframes');
  const [isAutoShutter, setIsAutoShutter] = useState(true);
  const [capturedKeyframes, setCapturedKeyframes] = useState<CapturedKeyframe[]>([]);
  const [liveMetrics, setLiveMetrics] = useState<FrameQualityMetrics | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [shutterFlash, setShutterFlash] = useState(false);

  // Analysis refs
  const prevGrayRef = useRef<Uint8ClampedArray | null>(null);
  const analysisTimerRef = useRef<NodeJS.Timeout | null>(null);
  const lastCaptureTimeRef = useRef<number>(0);
  const liveMetricsRef = useRef<FrameQualityMetrics | null>(null);
  liveMetricsRef.current = liveMetrics;
  const capturedKeyframesRef = useRef<CapturedKeyframe[]>(capturedKeyframes);
  capturedKeyframesRef.current = capturedKeyframes;

  // Auto-start camera when modal opens
  useEffect(() => {
    if (isOpen) {
      startCamera();
      // Restore cached session keyframes if recovering from accidental reload
      try {
        const cached = sessionStorage.getItem(`objectforge_camera_cache_${projectId}`);
        if (cached) {
          const parsed = JSON.parse(cached);
          if (Array.isArray(parsed) && parsed.length > 0) {
            // Note: DataURLs are preserved in sessionStorage
            setCapturedKeyframes(parsed);
          }
        }
      } catch {}
    } else {
      stopCamera();
    }
  }, [isOpen, projectId]);

  // Persist keyframes to sessionStorage for interruption recovery
  useEffect(() => {
    if (capturedKeyframes.length > 0) {
      try {
        // Save minimal metadata & dataUrls
        sessionStorage.setItem(
          `objectforge_camera_cache_${projectId}`,
          JSON.stringify(capturedKeyframes.slice(-36))
        );
      } catch {}
    }
  }, [capturedKeyframes, projectId]);

  // Manual Trigger Snapshot
  const triggerManualSnapshot = useCallback(async () => {
    const snap = await captureSnapshot();
    if (!snap) return;

    // Flash animation
    setShutterFlash(true);
    setTimeout(() => setShutterFlash(false), 150);

    const m = liveMetricsRef.current;
    const newKeyframe: CapturedKeyframe = {
      id: `kf_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
      blob: snap.blob,
      dataUrl: snap.dataUrl,
      sharpness: m?.sharpness || 35.0,
      exposure: m?.exposure || 0.5,
      timestamp: Date.now(),
      dHash: m?.dHash || '0000000000000000',
    };

    setCapturedKeyframes((prev) => [...prev, newKeyframe]);
    lastCaptureTimeRef.current = Date.now();
  }, [captureSnapshot]);

  // Live Frame Analyzer & Auto-Shutter loop (~4 Hz)
  useEffect(() => {
    if (!isStreaming || !videoRef.current) return;

    const runAnalysis = () => {
      if (!videoRef.current || videoRef.current.readyState < 2) return;
      const video = videoRef.current;
      const width = video.videoWidth || 640;
      const height = video.videoHeight || 480;

      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      ctx.drawImage(video, 0, 0, width, height);

      const { metrics, currentGrayBuffer } = analyzeCanvasFrame(
        ctx,
        width,
        height,
        prevGrayRef.current
      );
      prevGrayRef.current = currentGrayBuffer;
      setLiveMetrics(metrics);

      // Auto-Shutter Decision Logic:
      // 1. Must be in keyframes mode with auto-shutter enabled
      // 2. Cooldown of at least 800ms between captures
      // 3. Image must be sharp (metrics.isSharp) and camera not moving too fast (!metrics.isMovingTooFast)
      // 4. Must be perceptually different from previous keyframe (Hamming distance >= 8)
      const now = Date.now();
      const timeSinceLast = now - lastCaptureTimeRef.current;

      if (
        isAutoShutter &&
        captureMode === 'keyframes' &&
        timeSinceLast >= 900 &&
        metrics.isSharp &&
        !metrics.isMovingTooFast &&
        metrics.exposureStatus === 'optimal'
      ) {
        let isNovelView = true;
        const currentKfs = capturedKeyframesRef.current;
        if (currentKfs.length > 0) {
          const lastKf = currentKfs[currentKfs.length - 1];
          const dist = calculateHammingDistance(metrics.dHash, lastKf.dHash);
          if (dist < 6) {
            isNovelView = false; // Near-duplicate angle
          }
        }

        if (isNovelView) {
          triggerManualSnapshot();
        }
      }
    };

    analysisTimerRef.current = setInterval(runAnalysis, 250);
    return () => {
      if (analysisTimerRef.current) clearInterval(analysisTimerRef.current);
    };
  }, [isStreaming, isAutoShutter, captureMode, triggerManualSnapshot]);

  // Handle Video Recording Toggle
  const handleToggleVideoRecording = async () => {
    if (isRecording) {
      const blob = await stopRecording();
      if (blob && blob.size > 0) {
        const videoFile = new File([blob], `live_turntable_${Date.now()}.webm`, {
          type: blob.type || 'video/webm',
        });
        setIsSubmitting(true);
        try {
          await apiClient.uploadEvidence(projectId, videoFile);
          if (onEvidenceSubmitted) onEvidenceSubmitted();
          onClose();
        } catch (e: any) {
          setSubmitError(e.message || 'Failed to upload recorded video');
        } finally {
          setIsSubmitting(false);
        }
      }
    } else {
      startRecording();
    }
  };

  // Delete individual keyframe
  const handleDeleteKeyframe = (id: string) => {
    setCapturedKeyframes((prev) => prev.filter((k) => k.id !== id));
  };

  // Submit all keyframes to project
  const handleSubmitKeyframes = async () => {
    if (capturedKeyframes.length === 0) return;
    setIsSubmitting(true);
    setSubmitError(null);

    try {
      const files: File[] = [];
      for (let i = 0; i < capturedKeyframes.length; i++) {
        const kf = capturedKeyframes[i];
        let fileBlob = kf.blob;
        if (!fileBlob && kf.dataUrl) {
          // Recreate blob from dataUrl if needed
          const res = await fetch(kf.dataUrl);
          fileBlob = await res.blob();
        }
        const file = new File([fileBlob], `live_kf_${i + 1}_${kf.id}.jpg`, {
          type: 'image/jpeg',
        });
        files.push(file);
      }

      await apiClient.uploadEvidenceBatch(projectId, files);
      sessionStorage.removeItem(`objectforge_camera_cache_${projectId}`);
      if (onEvidenceSubmitted) onEvidenceSubmitted();
      onClose();
    } catch (err: any) {
      setSubmitError(err.message || 'Failed to submit captured keyframes.');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  // Compute 360° Circular Viewpoint Progress
  // Discretize into 12 circular sectors (30° each)
  const circularCheckpoints = Array.from({ length: 12 }, (_, i) => ({
    index: i,
    deg: i * 30,
    isCaptured: i < capturedKeyframes.length,
  }));
  const verifiedCoveragePct = Math.min(100, Math.round((capturedKeyframes.length / 24) * 100));

  return (
    <div className="fixed inset-0 z-50 bg-black/90 backdrop-blur-md flex items-center justify-center p-3 select-none">
      <div className="bg-surface border border-border rounded-2xl w-full max-w-4xl h-[92vh] shadow-2xl flex flex-col overflow-hidden text-xs">
        {/* Top Header */}
        <div className="p-3.5 border-b border-border flex items-center justify-between bg-surface-subdued">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-primary/20 border border-primary/30 flex items-center justify-center text-primary-light">
              <Camera className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white font-display tracking-tight flex items-center gap-2">
                <span>Intelligent Live Camera Capture</span>
                <span className="text-[10px] font-mono px-2 py-0.2 rounded bg-secondary/15 text-secondary border border-secondary/25">
                  WebRTC Direct
                </span>
              </h2>
              <p className="text-[11px] text-foreground-muted">
                Real-time Laplacian blur filtering, auto-shuttering &amp; orbital viewpoint tracking.
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            {/* Camera facing switcher */}
            <button
              onClick={switchFacingMode}
              disabled={!isStreaming}
              title={`Switch Camera (Currently: ${facingMode})`}
              className="p-1.5 rounded-lg border border-border bg-surface text-foreground-muted hover:text-white transition flex items-center space-x-1"
            >
              <SwitchCamera className="w-3.5 h-3.5" />
              <span className="text-[10px] font-mono capitalize hidden sm:inline">{facingMode}</span>
            </button>

            <button
              onClick={() => {
                stopCamera();
                onClose();
              }}
              aria-label="Close live camera"
              className="p-1.5 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Viewfinder & Interactive AR Overlay Container */}
        <div className="relative flex-1 bg-black flex items-center justify-center overflow-hidden">
          {/* Live Video Element */}
          <video
            ref={videoRef}
            playsInline
            muted
            autoPlay
            className={`w-full h-full object-cover transition-opacity duration-300 ${
              isStreaming ? 'opacity-100' : 'opacity-0'
            }`}
          />

          {/* Shutter Flash Animation */}
          {shutterFlash && (
            <div className="absolute inset-0 bg-white/70 z-30 pointer-events-none animate-out fade-out duration-150" />
          )}

          {/* Fallback / Permission Denied UI */}
          {(!isStreaming || permissionStatus === 'denied' || streamError) && (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center z-20 bg-background/95">
              <div className="w-12 h-12 rounded-2xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-400 mb-3">
                <ShieldAlert className="w-6 h-6" />
              </div>
              <h3 className="text-sm font-bold text-white font-display mb-1">
                {permissionStatus === 'denied'
                  ? 'Camera Permission Required'
                  : permissionStatus === 'unsupported'
                  ? 'Camera Access Unsupported'
                  : 'Starting Camera Stream...'}
              </h3>
              <p className="text-foreground-muted text-xs max-w-md mb-4 leading-relaxed">
                {streamError ||
                  'Please grant camera permissions in your browser address bar to capture real physical evidence directly.'}
              </p>

              <div className="flex gap-2">
                <button
                  onClick={() => startCamera()}
                  className="px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover text-white font-semibold flex items-center space-x-1.5 shadow-glow-primary transition"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Retry Camera</span>
                </button>
                <button
                  onClick={onClose}
                  className="px-4 py-2 rounded-xl border border-border bg-surface hover:bg-surface-elevated text-foreground font-medium transition"
                >
                  Upload Files Instead
                </button>
              </div>
            </div>
          )}

          {/* Live Viewfinder AR Overlay HUD */}
          {isStreaming && (
            <>
              {/* Top HUD Badges */}
              <div className="absolute top-3 left-3 right-3 z-20 flex items-center justify-between pointer-events-none">
                {/* Focus / Sharpness Metric */}
                <div className="flex items-center space-x-2">
                  <div
                    className={`px-2.5 py-1 rounded-xl backdrop-blur-md border text-[11px] font-mono flex items-center space-x-1.5 shadow ${
                      liveMetrics?.isSharp
                        ? 'bg-emerald-950/80 border-emerald-500/40 text-emerald-300'
                        : 'bg-rose-950/80 border-rose-500/40 text-rose-300'
                    }`}
                  >
                    <span
                      className={`w-2 h-2 rounded-full ${
                        liveMetrics?.isSharp ? 'bg-emerald-400 animate-pulse' : 'bg-rose-400'
                      }`}
                    />
                    <span>
                      {liveMetrics?.isSharp
                        ? `Sharp (${liveMetrics.sharpness})`
                        : `Blurry (${liveMetrics?.sharpness || 0}) — Hold Steady`}
                    </span>
                  </div>

                  {/* Exposure Status */}
                  <div className="px-2 py-1 rounded-xl bg-surface/80 backdrop-blur border border-border text-[11px] font-mono text-foreground-muted">
                    Exp: {liveMetrics?.exposure || 0.5} (
                    <span
                      className={
                        liveMetrics?.exposureStatus === 'optimal'
                          ? 'text-emerald-400'
                          : 'text-amber-400'
                      }
                    >
                      {liveMetrics?.exposureStatus || 'optimal'}
                    </span>
                    )
                  </div>
                </div>

                {/* Motion Warning Alert */}
                {liveMetrics?.isMovingTooFast && (
                  <div className="px-3 py-1 rounded-xl bg-amber-950/90 border border-amber-500 text-amber-200 font-semibold text-[11px] flex items-center space-x-1.5 animate-bounce shadow-lg">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                    <span>Slow down movement</span>
                  </div>
                )}
              </div>

              {/* Center Target Object Framing Reticle */}
              <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                <div className="w-56 h-56 border-2 border-secondary/40 rounded-2xl relative flex items-center justify-center shadow-[0_0_30px_rgba(6,182,212,0.1)]">
                  {/* Reticle corner marks */}
                  <div className="absolute -top-1 -left-1 w-4 h-4 border-t-2 border-l-2 border-secondary" />
                  <div className="absolute -top-1 -right-1 w-4 h-4 border-t-2 border-r-2 border-secondary" />
                  <div className="absolute -bottom-1 -left-1 w-4 h-4 border-b-2 border-l-2 border-secondary" />
                  <div className="absolute -bottom-1 -right-1 w-4 h-4 border-b-2 border-r-2 border-secondary" />

                  {/* Crosshair */}
                  <div className="w-2 h-2 rounded-full bg-secondary/80 animate-ping" />
                  <div className="absolute -bottom-6 text-[10px] font-mono text-secondary bg-surface/90 px-2 py-0.5 rounded border border-border">
                    Keep Object Centered
                  </div>
                </div>
              </div>

              {/* Bottom Right Orbital Coverage Compass */}
              <div className="absolute bottom-3 right-3 z-20 bg-surface/90 backdrop-blur-md border border-border p-2.5 rounded-xl text-center shadow-lg pointer-events-none">
                <div className="flex items-center justify-between text-[10px] font-semibold text-foreground-muted uppercase tracking-wider mb-1.5">
                  <span>Orbital Progress</span>
                  <span className="font-mono text-secondary">{verifiedCoveragePct}%</span>
                </div>
                {/* 12-dot circular orbital ring */}
                <div className="grid grid-cols-6 gap-1 w-24 mx-auto">
                  {circularCheckpoints.map((pt) => (
                    <div
                      key={pt.index}
                      className={`w-3 h-3 rounded-full border transition-all ${
                        pt.isCaptured
                          ? 'bg-secondary border-secondary shadow-[0_0_8px_rgba(6,182,212,0.6)]'
                          : 'bg-surface-elevated border-border'
                      }`}
                      title={`${pt.deg}° sector`}
                    />
                  ))}
                </div>
                <span className="text-[9px] text-foreground-muted block mt-1 font-mono">
                  {capturedKeyframes.length} / 24 Recommended
                </span>
              </div>
            </>
          )}
        </div>

        {/* Bottom Shutter & Controls Dock */}
        <div className="p-3 bg-surface-subdued border-t border-border flex flex-col space-y-3">
          {submitError && (
            <div className="p-2 rounded-xl bg-rose-950/40 border border-rose-800 text-rose-300 text-[11px] flex items-center space-x-1.5">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
              <span>{submitError}</span>
            </div>
          )}

          <div className="flex items-center justify-between">
            {/* Capture Mode Toggle (Keyframes vs Turntable Video) */}
            <div className="flex items-center space-x-1 bg-surface p-1 rounded-xl border border-border">
              <button
                onClick={() => setCaptureMode('keyframes')}
                className={`px-3 py-1 rounded-lg font-medium transition ${
                  captureMode === 'keyframes'
                    ? 'bg-primary text-white shadow-glow-primary'
                    : 'text-foreground-muted hover:text-white'
                }`}
              >
                Photos / Keyframes
              </button>
              <button
                onClick={() => setCaptureMode('video')}
                className={`px-3 py-1 rounded-lg font-medium transition ${
                  captureMode === 'video'
                    ? 'bg-secondary text-black font-semibold shadow-glow-secondary'
                    : 'text-foreground-muted hover:text-white'
                }`}
              >
                Turntable Video
              </button>
            </div>

            {/* Main Shutter Action Button */}
            <div className="flex items-center space-x-3">
              {captureMode === 'keyframes' ? (
                <>
                  {/* Auto-shutter toggle */}
                  <label className="flex items-center space-x-1.5 cursor-pointer text-[11px] text-foreground-muted hover:text-white">
                    <input
                      type="checkbox"
                      checked={isAutoShutter}
                      onChange={(e) => setIsAutoShutter(e.target.checked)}
                      className="rounded border-border bg-surface text-primary focus:ring-0"
                    />
                    <span>Auto-Keyframing</span>
                  </label>

                  {/* Manual Shutter Button */}
                  <button
                    onClick={triggerManualSnapshot}
                    disabled={!isStreaming}
                    className="w-11 h-11 rounded-full border-4 border-white/20 bg-primary hover:bg-primary-hover active:scale-95 text-white flex items-center justify-center shadow-glow-primary transition disabled:opacity-40"
                    title="Capture Keyframe (Spacebar)"
                  >
                    <div className="w-4 h-4 rounded-full bg-white" />
                  </button>
                </>
              ) : (
                /* Video Record Button */
                <button
                  onClick={handleToggleVideoRecording}
                  disabled={!isStreaming}
                  className={`px-4 py-2 rounded-xl font-semibold flex items-center space-x-2 transition shadow-lg ${
                    isRecording
                      ? 'bg-rose-600 hover:bg-rose-500 text-white animate-pulse'
                      : 'bg-secondary hover:bg-secondary-hover text-black'
                  }`}
                >
                  {isRecording ? (
                    <>
                      <Square className="w-4 h-4 fill-white" />
                      <span>Stop & Save ({recordingDuration}s)</span>
                    </>
                  ) : (
                    <>
                      <Play className="w-4 h-4 fill-black" />
                      <span>Record Turntable Sweep</span>
                    </>
                  )}
                </button>
              )}
            </div>

            {/* Submit / Finish Button */}
            <div>
              {captureMode === 'keyframes' && (
                <button
                  onClick={handleSubmitKeyframes}
                  disabled={capturedKeyframes.length === 0 || isSubmitting}
                  className="px-4 py-2 rounded-xl font-semibold bg-secondary hover:bg-secondary-hover text-black flex items-center space-x-1.5 shadow-glow-secondary transition disabled:opacity-40"
                >
                  {isSubmitting ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Submitting...</span>
                    </>
                  ) : (
                    <>
                      <span>Submit ({capturedKeyframes.length})</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
              )}
            </div>
          </div>

          {/* Captured Keyframes Thumbnail Strip */}
          {captureMode === 'keyframes' && capturedKeyframes.length > 0 && (
            <div className="pt-2 border-t border-border flex items-center space-x-2 overflow-x-auto pb-1">
              {capturedKeyframes.map((kf, idx) => (
                <div
                  key={kf.id}
                  className="relative group shrink-0 w-16 h-12 rounded-lg border border-border bg-black overflow-hidden"
                >
                  <img src={kf.dataUrl} alt={`Keyframe ${idx + 1}`} className="w-full h-full object-cover" />
                  <span className="absolute bottom-0 left-0 right-0 bg-black/70 text-[9px] font-mono text-center text-foreground-muted">
                    #{idx + 1}
                  </span>
                  <button
                    onClick={() => handleDeleteKeyframe(kf.id)}
                    className="absolute top-0.5 right-0.5 p-0.5 rounded bg-rose-600/90 text-white opacity-0 group-hover:opacity-100 transition"
                    title="Delete frame"
                  >
                    <Trash2 className="w-2.5 h-2.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
