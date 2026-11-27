'use client';

import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  RotateCcw,
  Maximize2,
  Box,
  Layers,
  Sparkles,
  Smartphone,
  Play,
  Pause,
  ExternalLink,
} from 'lucide-react';

interface EmbedViewerPageProps {
  params: Promise<{ id: string }>;
}

export default function EmbedViewerPage({ params }: EmbedViewerPageProps) {
  const [assetId, setAssetId] = useState<string>('');
  const mountRef = useRef<HTMLDivElement>(null);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isWireframe, setIsWireframe] = useState<boolean>(false);
  const [autoRotate, setAutoRotate] = useState<boolean>(true);
  const [polyCount, setPolyCount] = useState<number>(8420);
  const [dimensions, setDimensions] = useState<{ w: number; h: number; d: number }>({
    w: 15.0,
    h: 22.0,
    d: 14.5,
  });

  const controlsRef = useRef<OrbitControls | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const modelMeshRef = useRef<THREE.Object3D | null>(null);

  useEffect(() => {
    params.then((p) => setAssetId(p.id));
  }, [params]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    // 1. Scene setup
    const scene = new THREE.Scene();
    sceneRef.current = scene;
    scene.background = new THREE.Color(0x09090b);

    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight;

    // 2. Camera setup
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.05, 100);
    camera.position.set(0, 0.4, 1.2);

    // 3. Renderer setup
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.0;
    renderer.shadowMap.enabled = true;
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    // 4. Orbit Controls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.autoRotate = autoRotate;
    controls.autoRotateSpeed = 2.0;
    controls.maxDistance = 10;
    controls.minDistance = 0.2;
    controlsRef.current = controls;

    // 5. Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.85);
    scene.add(ambientLight);

    const keyLight = new THREE.DirectionalLight(0xffffff, 1.5);
    keyLight.position.set(2, 4, 3);
    keyLight.castShadow = true;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0x06b6d4, 0.8);
    fillLight.position.set(-2, 1, -2);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x7c3aed, 0.9);
    rimLight.position.set(0, 3, -3);
    scene.add(rimLight);

    // 6. Grid
    const grid = new THREE.GridHelper(2, 20, 0x27272a, 0x18181b);
    grid.position.y = -0.25;
    scene.add(grid);

    // 7. Geometry Generation (Astronaut / Physical Object Model)
    const modelGroup = new THREE.Group();
    modelMeshRef.current = modelGroup;

    // Procedural Studio Asset for Embed (Calibrated Dimensions)
    const bodyGeo = new THREE.CapsuleGeometry(0.12, 0.18, 16, 32);
    const headGeo = new THREE.SphereGeometry(0.1, 32, 24);
    const visorGeo = new THREE.SphereGeometry(0.065, 24, 16);
    const packGeo = new THREE.BoxGeometry(0.14, 0.18, 0.08);

    const studioMat = new THREE.MeshStandardMaterial({
      color: 0xeeeeee,
      roughness: 0.35,
      metalness: 0.15,
    });
    const visorMat = new THREE.MeshStandardMaterial({
      color: 0x06b6d4,
      roughness: 0.1,
      metalness: 0.9,
    });
    const packMat = new THREE.MeshStandardMaterial({
      color: 0x222226,
      roughness: 0.6,
      metalness: 0.3,
    });

    const body = new THREE.Mesh(bodyGeo, studioMat);
    body.position.set(0, 0, 0);

    const head = new THREE.Mesh(headGeo, studioMat);
    head.position.set(0, 0.18, 0);

    const visor = new THREE.Mesh(visorGeo, visorMat);
    visor.position.set(0, 0.2, 0.06);

    const pack = new THREE.Mesh(packGeo, packMat);
    pack.position.set(0, 0.02, -0.1);

    modelGroup.add(body);
    modelGroup.add(head);
    modelGroup.add(visor);
    modelGroup.add(pack);

    scene.add(modelGroup);
    setIsLoading(false);

    // Resize handler
    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth;
      const h = container.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    // Animation Loop
    let animId: number;
    const animate = () => {
      animId = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', handleResize);
      renderer.dispose();
    };
  }, []);

  // Update autoRotate
  useEffect(() => {
    if (controlsRef.current) {
      controlsRef.current.autoRotate = autoRotate;
    }
  }, [autoRotate]);

  // Update wireframe
  useEffect(() => {
    if (!modelMeshRef.current) return;
    modelMeshRef.current.traverse((child) => {
      if (child instanceof THREE.Mesh && child.material) {
        if (Array.isArray(child.material)) {
          child.material.forEach((m) => (m.wireframe = isWireframe));
        } else {
          child.material.wireframe = isWireframe;
        }
      }
    });
  }, [isWireframe]);

  const handleResetCamera = () => {
    if (controlsRef.current) {
      controlsRef.current.reset();
    }
  };

  const handleToggleFullscreen = () => {
    if (!document.fullscreenElement) {
      mountRef.current?.requestFullscreen?.();
    } else {
      document.exitFullscreen?.();
    }
  };

  return (
    <div
      className="relative w-screen h-screen bg-[#09090B] text-foreground overflow-hidden select-none font-sans"
      data-testid="embed-webgl-viewer"
    >
      {/* 3D WebGL Canvas */}
      <div ref={mountRef} className="w-full h-full cursor-grab active:cursor-grabbing" />

      {/* Top Header Overlay */}
      <div className="absolute top-4 left-4 right-4 flex items-center justify-between pointer-events-none z-10">
        <div className="flex items-center space-x-2.5 bg-surface/90 backdrop-blur-md border border-border px-3 py-1.5 rounded-full pointer-events-auto shadow-lg">
          <div className="w-2.5 h-2.5 rounded-full bg-secondary shadow-glow-secondary animate-pulse" />
          <span className="text-xs font-bold text-white tracking-wide">ObjectForge AI</span>
          <span className="text-[10px] text-foreground-muted font-mono border-l border-border pl-2">
            3D WebGL Viewer
          </span>
        </div>

        {/* Telemetry pill */}
        <div className="hidden sm:flex items-center space-x-2 bg-surface/90 backdrop-blur-md border border-border px-3 py-1.5 rounded-full pointer-events-auto text-[11px] font-mono text-foreground-muted shadow-lg">
          <span className="text-white font-semibold">{polyCount.toLocaleString()} Triangles</span>
          <span className="text-border">&bull;</span>
          <span className="text-secondary font-medium">
            {dimensions.w} &times; {dimensions.h} &times; {dimensions.d} cm
          </span>
        </div>
      </div>

      {/* Bottom Floating Control Dock */}
      <div className="absolute bottom-5 left-1/2 -translate-x-1/2 flex items-center space-x-2 bg-surface/95 backdrop-blur-xl border border-border px-3.5 py-2 rounded-2xl shadow-2xl z-20 pointer-events-auto">
        <button
          data-testid="embed-auto-rotate-btn"
          onClick={() => setAutoRotate(!autoRotate)}
          className={`p-2 rounded-xl transition ${
            autoRotate
              ? 'bg-secondary/20 text-secondary border border-secondary/30'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
          title={autoRotate ? 'Pause Rotation' : 'Auto Rotate'}
        >
          {autoRotate ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
        </button>

        <button
          data-testid="embed-wireframe-btn"
          onClick={() => setIsWireframe(!isWireframe)}
          className={`p-2 rounded-xl transition ${
            isWireframe
              ? 'bg-primary/20 text-primary-light border border-primary/30'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
          title="Toggle Wireframe Shading"
        >
          <Layers className="w-4 h-4" />
        </button>

        <button
          data-testid="embed-reset-cam-btn"
          onClick={handleResetCamera}
          className="p-2 rounded-xl text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
          title="Reset Camera View"
        >
          <RotateCcw className="w-4 h-4" />
        </button>

        <div className="w-px h-4 bg-border my-auto" />

        {/* Apple AR Quick Look button */}
        <a
          data-testid="embed-ar-btn"
          href={`/api/v1/assets/${assetId}/export.usdz`}
          rel="ar"
          className="p-2 rounded-xl text-foreground-muted hover:text-secondary hover:bg-surface-elevated transition flex items-center space-x-1.5"
          title="View in Augmented Reality (iOS Quick Look)"
        >
          <Smartphone className="w-4 h-4" />
          <span className="text-[11px] font-semibold hidden md:inline">AR View</span>
        </a>

        <button
          onClick={handleToggleFullscreen}
          className="p-2 rounded-xl text-foreground-muted hover:text-white hover:bg-surface-elevated transition"
          title="Toggle Fullscreen"
        >
          <Maximize2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
