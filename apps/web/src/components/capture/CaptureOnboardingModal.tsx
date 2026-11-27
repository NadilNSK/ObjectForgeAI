'use client';

import React, { useState } from 'react';
import {
  Compass,
  Camera,
  Video,
  Layers,
  Radio,
  CheckCircle2,
  Sparkles,
  ShieldAlert,
  Ruler,
  Sun,
  X,
  ChevronRight,
  ChevronLeft,
  ArrowRight,
  HelpCircle,
  Eye,
  Info,
} from 'lucide-react';

interface CaptureOnboardingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectProfile?: (profile: 'quick' | 'accurate' | 'professional') => void;
  onOpenLiveCamera?: () => void;
}

export default function CaptureOnboardingModal({
  isOpen,
  onClose,
  onSelectProfile,
  onOpenLiveCamera,
}: CaptureOnboardingModalProps) {
  const [step, setStep] = useState<number>(1);
  const [selectedModality, setSelectedModality] = useState<'photos' | 'video' | 'mixed' | 'live'>('photos');
  const [selectedProfile, setSelectedProfile] = useState<'quick' | 'accurate' | 'professional'>('accurate');

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4 select-none">
      <div className="bg-surface border border-border rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
        {/* Modal Header */}
        <div className="p-4 border-b border-border flex items-center justify-between bg-surface-subdued">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-primary/20 border border-primary/30 flex items-center justify-center text-primary-light">
              <Compass className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white font-display tracking-tight">
                Intelligent Capture Guide &amp; Onboarding
              </h2>
              <p className="text-[11px] text-foreground-muted">
                Step {step} of 4: {step === 1 ? 'Select Modality' : step === 2 ? 'Capture Profile' : step === 3 ? 'Orbital Instructions' : 'Material & Scale Guidance'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto space-y-5 text-xs flex-1">
          {/* STEP 1: MODALITY SELECTION */}
          {step === 1 && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-white text-sm">Choose Your Capture Modality</h3>
                <p className="text-foreground-muted mt-1 text-xs">
                  ObjectForge AI reconstructs physical objects from distinct visual input modalities. Select how you plan to record the physical object.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {/* Photographs */}
                <button
                  type="button"
                  onClick={() => setSelectedModality('photos')}
                  className={`p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                    selectedModality === 'photos'
                      ? 'border-primary bg-primary/10 shadow-glow-primary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <Camera className="w-5 h-5 text-secondary" />
                    {selectedModality === 'photos' && <CheckCircle2 className="w-4 h-4 text-primary-light" />}
                  </div>
                  <h4 className="font-bold text-white text-xs">Multi-View Photographs</h4>
                  <p className="text-[11px] text-foreground-muted mt-1 leading-relaxed">
                    Overlapping high-resolution stills taken along concentric orbital arcs. Ideal for high-fidelity photogrammetry.
                  </p>
                </button>

                {/* Turntable Video */}
                <button
                  type="button"
                  onClick={() => setSelectedModality('video')}
                  className={`p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                    selectedModality === 'video'
                      ? 'border-primary bg-primary/10 shadow-glow-primary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <Video className="w-5 h-5 text-secondary" />
                    {selectedModality === 'video' && <CheckCircle2 className="w-4 h-4 text-primary-light" />}
                  </div>
                  <h4 className="font-bold text-white text-xs">Turntable Video</h4>
                  <p className="text-[11px] text-foreground-muted mt-1 leading-relaxed">
                    A continuous 360° video orbit around the object or turntable rotation. Keyframes extracted automatically.
                  </p>
                </button>

                {/* Mixed Evidence */}
                <button
                  type="button"
                  onClick={() => setSelectedModality('mixed')}
                  className={`p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                    selectedModality === 'mixed'
                      ? 'border-primary bg-primary/10 shadow-glow-primary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <Layers className="w-5 h-5 text-primary-light" />
                    {selectedModality === 'mixed' && <CheckCircle2 className="w-4 h-4 text-primary-light" />}
                  </div>
                  <h4 className="font-bold text-white text-xs">Mixed Evidence</h4>
                  <p className="text-[11px] text-foreground-muted mt-1 leading-relaxed">
                    Combines high-res hero photographs with smooth video sweeps to fill hidden cavities and topological holes.
                  </p>
                </button>

                {/* Live Camera Capture */}
                <button
                  type="button"
                  onClick={() => {
                    setSelectedModality('live');
                    if (onOpenLiveCamera) {
                      onClose();
                      onOpenLiveCamera();
                    }
                  }}
                  className={`p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                    selectedModality === 'live'
                      ? 'border-secondary bg-secondary/10 shadow-glow-secondary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <Radio className="w-5 h-5 text-secondary animate-pulse" />
                      <span className="text-[10px] font-mono uppercase bg-secondary/15 text-secondary px-2 py-0.5 rounded border border-secondary/30">
                        Live WebRTC
                      </span>
                    </div>
                    <h4 className="font-bold text-white text-xs">Live Camera Feed</h4>
                    <p className="text-[11px] text-foreground-muted mt-1 leading-relaxed">
                      Real-time interactive camera guide with AR coverage tracking and live keyframe evaluation.
                    </p>
                  </div>
                  <div className="mt-2 text-[10px] text-secondary font-semibold flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Launch Viewfinder</span>
                  </div>
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: CAPTURE PROFILES */}
          {step === 2 && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-white text-sm">Select Your Target Reconstruction Profile</h3>
                <p className="text-foreground-muted mt-1 text-xs">
                  Choose between fast generative estimation, standard physical photogrammetry, or professional studio inspection.
                </p>
              </div>

              <div className="space-y-3">
                {/* Quick AI */}
                <button
                  type="button"
                  onClick={() => setSelectedProfile('quick')}
                  className={`w-full p-4 rounded-xl border text-left transition flex items-start justify-between ${
                    selectedProfile === 'quick'
                      ? 'border-primary bg-primary/10 shadow-glow-primary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <Sparkles className="w-4 h-4 text-primary-light" />
                      <h4 className="font-bold text-white text-xs">Quick AI Profile</h4>
                      <span className="text-[10px] bg-primary/20 text-primary-light px-2 py-0.5 rounded font-mono">16–24 Photos</span>
                    </div>
                    <p className="text-[11px] text-foreground-muted">
                      1 single eye-level orbital ring. Uses neural TripoSR priors to complete unobserved geometry. Best for fast prototyping.
                    </p>
                  </div>
                  {selectedProfile === 'quick' && <CheckCircle2 className="w-4 h-4 text-primary-light shrink-0 mt-1" />}
                </button>

                {/* Accurate Scan */}
                <button
                  type="button"
                  onClick={() => setSelectedProfile('accurate')}
                  className={`w-full p-4 rounded-xl border text-left transition flex items-start justify-between ${
                    selectedProfile === 'accurate'
                      ? 'border-secondary bg-secondary/10 shadow-glow-secondary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <Camera className="w-4 h-4 text-secondary" />
                      <h4 className="font-bold text-white text-xs">Accurate Multi-View Scan (Recommended)</h4>
                      <span className="text-[10px] bg-secondary/20 text-secondary px-2 py-0.5 rounded font-mono">32–48 Photos</span>
                    </div>
                    <p className="text-[11px] text-foreground-muted">
                      2 concentric orbital rings (0° eye-level + 45° high-angle). Genuine Structure-from-Motion and dense Multi-View Stereo.
                    </p>
                  </div>
                  {selectedProfile === 'accurate' && <CheckCircle2 className="w-4 h-4 text-secondary shrink-0 mt-1" />}
                </button>

                {/* Professional Studio */}
                <button
                  type="button"
                  onClick={() => setSelectedProfile('professional')}
                  className={`w-full p-4 rounded-xl border text-left transition flex items-start justify-between ${
                    selectedProfile === 'professional'
                      ? 'border-primary bg-primary/10 shadow-glow-primary'
                      : 'border-border bg-surface-subdued hover:border-border-active'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <Compass className="w-4 h-4 text-primary-light" />
                      <h4 className="font-bold text-white text-xs">Professional Studio Inspection</h4>
                      <span className="text-[10px] bg-primary/20 text-primary-light px-2 py-0.5 rounded font-mono">60–100+ Photos</span>
                    </div>
                    <p className="text-[11px] text-foreground-muted">
                      3 full orbital rings (Eye level, 45° angle, and top zenith 75°). Preserves millimeter dimensional accuracy and fine surface textures.
                    </p>
                  </div>
                  {selectedProfile === 'professional' && <CheckCircle2 className="w-4 h-4 text-primary-light shrink-0 mt-1" />}
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: ORBITAL INSTRUCTIONS */}
          {step === 3 && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-white text-sm">Orbital Ring Pattern &amp; Overlap Rules</h3>
                <p className="text-foreground-muted mt-1 text-xs">
                  Follow these step-by-step camera trajectory rules to ensure 100% photogrammetry feature matching.
                </p>
              </div>

              <div className="bg-surface-subdued p-4 rounded-xl border border-border space-y-3 font-mono text-[11px]">
                <div className="flex items-center space-x-2 text-secondary font-semibold">
                  <Camera className="w-4 h-4" />
                  <span>The 60% Overlap Rule</span>
                </div>
                <p className="text-foreground-muted leading-relaxed font-sans text-xs">
                  Every adjacent photograph must share at least <strong>60% to 70%</strong> of visual surface area with the previous frame. Never jump abruptly between angles.
                </p>

                <div className="grid grid-cols-3 gap-2 pt-2 border-t border-border/80">
                  <div className="bg-surface p-2.5 rounded-lg border border-border">
                    <span className="text-primary-light font-bold block">Pass 1: Eye Level</span>
                    <span className="text-[10px] text-foreground-muted font-sans">0° to 15° elevation. Walk 360° around object taking 16–24 photos.</span>
                  </div>
                  <div className="bg-surface p-2.5 rounded-lg border border-border">
                    <span className="text-secondary font-bold block">Pass 2: High Angle</span>
                    <span className="text-[10px] text-foreground-muted font-sans">30° to 45° elevation. Walk 360° around object looking downward.</span>
                  </div>
                  <div className="bg-surface p-2.5 rounded-lg border border-border">
                    <span className="text-emerald-400 font-bold block">Pass 3: Top Zenith</span>
                    <span className="text-[10px] text-foreground-muted font-sans">60° to 80° elevation. Capture downward top perspectives.</span>
                  </div>
                </div>
              </div>

              <div className="p-3 bg-surface-subdued border border-border rounded-xl flex items-start space-x-2 text-xs">
                <Sun className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                <span className="text-foreground-muted">
                  <strong>Lighting Rule:</strong> Keep lighting constant! Never move the light source between shots. Move the camera around the object, not the lights.
                </span>
              </div>
            </div>
          )}

          {/* STEP 4: DIFFICULT MATERIALS & SCALE CALIBRATION */}
          {step === 4 && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-white text-sm">Difficult Materials &amp; Scale Calibration</h3>
                <p className="text-foreground-muted mt-1 text-xs">
                  Physical objects with reflections, transparency, or uniform surfaces require specific preparation.
                </p>
              </div>

              {/* Material Guidance Cards */}
              <div className="space-y-2">
                <div className="p-3 bg-surface-subdued border border-border rounded-xl flex items-start space-x-2.5">
                  <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                  <div>
                    <h5 className="font-semibold text-white">Reflective &amp; Metallic Objects</h5>
                    <p className="text-[11px] text-foreground-muted mt-0.5 leading-relaxed">
                      Direct specular highlights shift as the camera moves, confusing feature matching. Use indirect diffused lighting, a circular polarizing (CPL) filter, or scanning spray (AESUB / cyclododecane).
                    </p>
                  </div>
                </div>

                <div className="p-3 bg-surface-subdued border border-border rounded-xl flex items-start space-x-2.5">
                  <Eye className="w-4 h-4 text-primary-light shrink-0 mt-0.5" />
                  <div>
                    <h5 className="font-semibold text-white">Glass &amp; Transparent Surfaces</h5>
                    <p className="text-[11px] text-foreground-muted mt-0.5 leading-relaxed">
                      Photogrammetry cannot triangulate clear optical surfaces. Apply temporary dulling spray or washable chalk powder to create surface texture before scanning.
                    </p>
                  </div>
                </div>

                <div className="p-3 bg-surface-subdued border border-border rounded-xl flex items-start space-x-2.5">
                  <Ruler className="w-4 h-4 text-secondary shrink-0 mt-0.5" />
                  <div>
                    <h5 className="font-semibold text-white">Scale Calibration Guidance</h5>
                    <p className="text-[11px] text-foreground-muted mt-0.5 leading-relaxed">
                      Place a known physical reference (millimeter ruler, coin, or calibration grid) adjacent to the object. Keep it stationary across all orbital passes.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="p-4 border-t border-border flex items-center justify-between bg-surface-subdued">
          {step > 1 ? (
            <button
              onClick={() => setStep(step - 1)}
              className="px-3.5 py-1.5 rounded-xl border border-border hover:bg-surface text-foreground-muted hover:text-white transition flex items-center space-x-1"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              <span>Back</span>
            </button>
          ) : (
            <div />
          )}

          {step < 4 ? (
            <button
              onClick={() => setStep(step + 1)}
              className="px-4 py-1.5 rounded-xl font-semibold bg-primary hover:bg-primary-hover text-white shadow-glow-primary transition flex items-center space-x-1"
            >
              <span>Next</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          ) : (
            <button
              onClick={() => {
                if (onSelectProfile) onSelectProfile(selectedProfile);
                onClose();
              }}
              className="px-5 py-1.5 rounded-xl font-semibold bg-secondary hover:bg-secondary-hover text-black font-semibold shadow-glow-secondary transition flex items-center space-x-1.5"
            >
              <span>Start Capturing Evidence</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
