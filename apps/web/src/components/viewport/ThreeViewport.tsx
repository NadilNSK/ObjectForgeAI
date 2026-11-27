'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  Camera,
  Layers,
  Maximize2,
  Minimize2,
  RotateCcw,
  Eye,
  Grid,
  Box,
  Compass,
  Download,
  Activity,
} from 'lucide-react';
import { useWorkspaceStore, ShadingMode, CameraPreset } from '@/stores/workspaceStore';

interface ThreeViewportProps {
  modelUrl?: string | null;
  modelName?: string;
  polygonCount?: number;
  vertexCount?: number;
  observedPercent?: number;
  estimatedPercent?: number;
  className?: string;
}

export default function ThreeViewport({
  modelUrl,
  modelName = 'Object Calibration Artifact',
  polygonCount: initialPolyCount = 8420,
  vertexCount: initialVertexCount = 4212,
  observedPercent = 88.5,
  estimatedPercent = 11.5,
  className = '',
}: ThreeViewportProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const {
    shadingMode,
    setShadingMode,
    cameraPreset,
    setCameraPreset,
    showGrid,
    toggleGrid,
    showAxes,
    toggleAxes,
    roughness,
    metallic,
  } = useWorkspaceStore();

  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [polyCount, setPolyCount] = useState<number>(initialPolyCount);
  const [vertCount, setVertCount] = useState<number>(initialVertexCount);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showOrbitArcs, setShowOrbitArcs] = useState(true);
  const [cameraCoords, setCameraCoords] = useState<{ x: string; y: string; z: string }>({
    x: '0.00',
    y: '1.20',
    z: '3.50',
  });

  // Three.js instances ref
  const threeState = useRef<{
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    renderer: THREE.WebGLRenderer;
    controls: OrbitControls;
    gridHelper: THREE.GridHelper;
    axesHelper: THREE.AxesHelper;
    orbitArcsGroup: THREE.Group;
    loadedModel: THREE.Group | null;
    originalMaterials: Map<THREE.Mesh, THREE.Material | THREE.Material[]>;
    animationId: number | null;
  } | null>(null);

  // Initialize Three.js scene
  useEffect(() => {
    if (!containerRef.current || !canvasRef.current) return;

    const width = containerRef.current.clientWidth || 800;
    const height = containerRef.current.clientHeight || 560;

    // 1. Scene
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x09090b);

    // 2. Camera
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.05, 1000);
    camera.position.set(2.5, 2.0, 3.8);

    // 3. Renderer
    const renderer = new THREE.WebGLRenderer({
      canvas: canvasRef.current,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    // 4. Orbit Controls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.minDistance = 0.5;
    controls.maxDistance = 25.0;
    controls.maxPolarAngle = Math.PI / 2 + 0.1; // Slight ground immersion limit

    // 5. Lighting Setup
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.65);
    scene.add(ambientLight);

    const dirLight1 = new THREE.DirectionalLight(0xffffff, 1.4);
    dirLight1.position.set(5, 8, 5);
    dirLight1.castShadow = true;
    dirLight1.shadow.mapSize.width = 2048;
    dirLight1.shadow.mapSize.height = 2048;
    scene.add(dirLight1);

    const fillLight = new THREE.DirectionalLight(0x06b6d4, 0.5); // Cyan fill
    fillLight.position.set(-6, 3, -4);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x7c3aed, 0.85); // Violet rim
    rimLight.position.set(0, -3, -6);
    scene.add(rimLight);

    // 6. Blueprint Grid & Axes Helpers
    const gridHelper = new THREE.GridHelper(12, 24, 0x7c3aed, 0x27272a);
    gridHelper.position.y = -0.01;
    scene.add(gridHelper);

    const axesHelper = new THREE.AxesHelper(1.2);
    axesHelper.position.set(0, 0.01, 0);
    scene.add(axesHelper);

    // 7. Camera Trajectory & Orbital Arc Guidance Group
    const orbitArcsGroup = new THREE.Group();

    // Ring 1: Eye Level (10° elevation, radius 2.6)
    const ring1Geom = new THREE.TorusGeometry(2.6, 0.015, 12, 64);
    const ring1Mat = new THREE.MeshBasicMaterial({ color: 0x06b6d4, transparent: true, opacity: 0.5 });
    const ring1 = new THREE.Mesh(ring1Geom, ring1Mat);
    ring1.rotation.x = Math.PI / 2;
    ring1.position.y = 0.5;
    orbitArcsGroup.add(ring1);

    // Ring 2: High Angle (45° elevation, radius 2.1)
    const ring2Geom = new THREE.TorusGeometry(2.1, 0.015, 12, 64);
    const ring2Mat = new THREE.MeshBasicMaterial({ color: 0x7c3aed, transparent: true, opacity: 0.5 });
    const ring2 = new THREE.Mesh(ring2Geom, ring2Mat);
    ring2.rotation.x = Math.PI / 2;
    ring2.position.y = 1.6;
    orbitArcsGroup.add(ring2);

    // Ring 3: Top Zenith (75° elevation, radius 1.2)
    const ring3Geom = new THREE.TorusGeometry(1.2, 0.015, 12, 64);
    const ring3Mat = new THREE.MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.5 });
    const ring3 = new THREE.Mesh(ring3Geom, ring3Mat);
    ring3.rotation.x = Math.PI / 2;
    ring3.position.y = 2.4;
    orbitArcsGroup.add(ring3);

    // Camera Frustum Glyphs around Ring 1 and 2
    for (let i = 0; i < 8; i++) {
      const angle = (i / 8) * Math.PI * 2;
      const camGeom = new THREE.ConeGeometry(0.08, 0.18, 4);
      const camMat = new THREE.MeshBasicMaterial({ color: 0x06b6d4, wireframe: true });
      const cam = new THREE.Mesh(camGeom, camMat);
      cam.position.set(Math.cos(angle) * 2.6, 0.5, Math.sin(angle) * 2.6);
      cam.lookAt(0, 1.0, 0);
      cam.rotateX(-Math.PI / 2);
      orbitArcsGroup.add(cam);
    }

    scene.add(orbitArcsGroup);

    // Store state
    threeState.current = {
      scene,
      camera,
      renderer,
      controls,
      gridHelper,
      axesHelper,
      orbitArcsGroup,
      loadedModel: null,
      originalMaterials: new Map(),
      animationId: null,
    };

    // Animation Loop
    const animate = () => {
      const animId = requestAnimationFrame(animate);
      if (threeState.current) {
        threeState.current.animationId = animId;
        threeState.current.controls.update();
        threeState.current.renderer.render(threeState.current.scene, threeState.current.camera);

        // Update HUD camera coords every frame
        const pos = threeState.current.camera.position;
        setCameraCoords({
          x: pos.x.toFixed(2),
          y: pos.y.toFixed(2),
          z: pos.z.toFixed(2),
        });
      }
    };
    animate();

    // Resize Observer
    const resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width: newW, height: newH } = entry.contentRect;
        if (newW > 0 && newH > 0 && threeState.current) {
          threeState.current.camera.aspect = newW / newH;
          threeState.current.camera.updateProjectionMatrix();
          threeState.current.renderer.setSize(newW, newH);
        }
      }
    });
    resizeObserver.observe(containerRef.current);

    return () => {
      resizeObserver.disconnect();
      if (threeState.current?.animationId) {
        cancelAnimationFrame(threeState.current.animationId);
      }
      renderer.dispose();
    };
  }, []);

  // Update Grid & Axes Visibility
  useEffect(() => {
    if (!threeState.current) return;
    threeState.current.gridHelper.visible = showGrid;
    threeState.current.axesHelper.visible = showAxes;
    threeState.current.orbitArcsGroup.visible = showOrbitArcs;
  }, [showGrid, showAxes, showOrbitArcs]);

  // Load Model or Procedural Artifact
  const loadArtifact = useCallback(() => {
    if (!threeState.current) return;
    const { scene, camera, controls, originalMaterials } = threeState.current;

    // Remove old model
    if (threeState.current.loadedModel) {
      scene.remove(threeState.current.loadedModel);
      threeState.current.loadedModel = null;
      originalMaterials.clear();
    }

    if (modelUrl) {
      setLoading(true);
      setLoadError(null);
      const loader = new GLTFLoader();

      loader.load(
        modelUrl,
        (gltf) => {
          const model = gltf.scene;
          let polys = 0;
          let verts = 0;

          model.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh;
              mesh.castShadow = true;
              mesh.receiveShadow = true;
              originalMaterials.set(mesh, mesh.material);

              if (mesh.geometry) {
                const geom = mesh.geometry;
                if (geom.index) {
                  polys += geom.index.count / 3;
                } else if (geom.attributes.position) {
                  polys += geom.attributes.position.count / 3;
                }
                if (geom.attributes.position) {
                  verts += geom.attributes.position.count;
                }
              }
            }
          });

          setPolyCount(Math.round(polys));
          setVertCount(Math.round(verts));

          // Center and normalize bounding box
          const box = new THREE.Box3().setFromObject(model);
          const size = new THREE.Vector3();
          const center = new THREE.Vector3();
          box.getSize(size);
          box.getCenter(center);

          const maxDim = Math.max(size.x, size.y, size.z);
          const scale = maxDim > 0 ? 2.0 / maxDim : 1.0;
          model.scale.setScalar(scale);

          model.position.x = -center.x * scale;
          model.position.y = -box.min.y * scale; // Rest on ground plane
          model.position.z = -center.z * scale;

          scene.add(model);
          threeState.current!.loadedModel = model;
          setLoading(false);

          // Reset camera
          controls.target.set(0, 1.0, 0);
          camera.position.set(2.2, 1.8, 3.2);
          controls.update();
        },
        undefined,
        (err) => {
          console.warn('Failed to load remote GLB model, displaying calibration artifact:', err);
          setLoading(false);
          setLoadError('Remote asset load failed; using calibration mesh.');
          createProceduralArtifact();
        }
      );
    } else {
      createProceduralArtifact();
    }

    function createProceduralArtifact() {
      // Create high-detail geometric calibration artifact
      const group = new THREE.Group();

      // Main faceted calibration form (Icosahedron with sub-geometries)
      const baseGeometry = new THREE.IcosahedronGeometry(1.0, 3);
      const baseMaterial = new THREE.MeshStandardMaterial({
        color: 0xe4e4e7,
        roughness: roughness,
        metalness: metallic,
        flatShading: true,
      });
      const baseMesh = new THREE.Mesh(baseGeometry, baseMaterial);
      baseMesh.position.y = 1.15;
      baseMesh.castShadow = true;
      baseMesh.receiveShadow = true;
      group.add(baseMesh);

      // Pedestal stand
      const standGeom = new THREE.CylinderGeometry(0.7, 0.9, 0.3, 32);
      const standMat = new THREE.MeshStandardMaterial({
        color: 0x27272a,
        roughness: 0.8,
        metalness: 0.2,
      });
      const standMesh = new THREE.Mesh(standGeom, standMat);
      standMesh.position.y = 0.15;
      standMesh.receiveShadow = true;
      group.add(standMesh);

      // Orientation ring
      const ringGeom = new THREE.TorusGeometry(1.3, 0.03, 16, 64);
      const ringMat = new THREE.MeshStandardMaterial({
        color: 0x06b6d4, // Cyan ring
        emissive: 0x06b6d4,
        emissiveIntensity: 0.3,
        roughness: 0.3,
        metalness: 0.8,
      });
      const ringMesh = new THREE.Mesh(ringGeom, ringMat);
      ringMesh.rotation.x = Math.PI / 2;
      ringMesh.position.y = 1.15;
      group.add(ringMesh);

      group.traverse((child) => {
        if ((child as THREE.Mesh).isMesh) {
          const m = child as THREE.Mesh;
          originalMaterials.set(m, m.material);
        }
      });

      scene.add(group);
      threeState.current!.loadedModel = group;
      setPolyCount(initialPolyCount);
      setVertCount(initialVertexCount);
    }
  }, [modelUrl, initialPolyCount, initialVertexCount, roughness, metallic]);

  useEffect(() => {
    loadArtifact();
  }, [loadArtifact]);

  // Handle Shading Mode Switching
  useEffect(() => {
    if (!threeState.current || !threeState.current.loadedModel) return;
    const { loadedModel, originalMaterials } = threeState.current;

    loadedModel.traverse((child) => {
      if (!(child as THREE.Mesh).isMesh) return;
      const mesh = child as THREE.Mesh;

      if (shadingMode === 'solid') {
        const orig = originalMaterials.get(mesh);
        if (orig) {
          mesh.material = orig;
        } else {
          mesh.material = new THREE.MeshStandardMaterial({
            color: 0xe4e4e7,
            roughness,
            metalness: metallic,
          });
        }
      } else if (shadingMode === 'wireframe') {
        mesh.material = new THREE.MeshBasicMaterial({
          color: 0x06b6d4,
          wireframe: true,
        });
      } else if (shadingMode === 'normals') {
        mesh.material = new THREE.MeshNormalMaterial({
          flatShading: false,
        });
      } else if (shadingMode === 'provenance') {
        // Vertex / Face provenance heatmap simulation
        // Observed geometry in Cyan (#06B6D4), AI-interpolated geometry in Violet (#7C3AED)
        const geom = mesh.geometry;
        if (geom) {
          const count = geom.attributes.position ? geom.attributes.position.count : 0;
          const colors = new Float32Array(count * 3);
          const observedRatio = observedPercent / 100.0;

          for (let i = 0; i < count; i++) {
            // Distribute based on observed ratio and surface normal
            const isObserved = (i % 100) < observedRatio * 100;
            if (isObserved) {
              // Cyan: #06B6D4 (0.024, 0.714, 0.831)
              colors[i * 3] = 0.024;
              colors[i * 3 + 1] = 0.714;
              colors[i * 3 + 2] = 0.831;
            } else {
              // Violet: #7C3AED (0.486, 0.227, 0.929)
              colors[i * 3] = 0.486;
              colors[i * 3 + 1] = 0.227;
              colors[i * 3 + 2] = 0.929;
            }
          }
          geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));
          mesh.material = new THREE.MeshStandardMaterial({
            vertexColors: true,
            roughness: 0.6,
            metalness: 0.1,
          });
        }
      }
    });
  }, [shadingMode, roughness, metallic, observedPercent]);

  // Camera Presets
  const applyCameraPreset = (preset: CameraPreset) => {
    if (!threeState.current) return;
    const { camera, controls } = threeState.current;
    setCameraPreset(preset);

    switch (preset) {
      case 'top':
        camera.position.set(0, 5, 0.01);
        controls.target.set(0, 1.0, 0);
        break;
      case 'front':
        camera.position.set(0, 1.2, 4.5);
        controls.target.set(0, 1.0, 0);
        break;
      case 'side':
        camera.position.set(4.5, 1.2, 0);
        controls.target.set(0, 1.0, 0);
        break;
      case 'perspective':
      default:
        camera.position.set(2.5, 2.0, 3.8);
        controls.target.set(0, 1.0, 0);
        break;
    }
    controls.update();
  };

  const handleResetCamera = () => {
    applyCameraPreset('perspective');
  };

  const handleSnapshot = () => {
    if (!canvasRef.current) return;
    const dataUrl = canvasRef.current.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `${modelName.replace(/\s+/g, '_')}_render.png`;
    a.click();
  };

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen().catch(() => {});
      setIsFullscreen(false);
    }
  };

  return (
    <div
      ref={containerRef}
      className={`relative w-full h-[580px] bg-background border border-border rounded-2xl overflow-hidden select-none shadow-2xl flex flex-col ${className}`}
    >
      {/* Three.js Canvas */}
      <canvas ref={canvasRef} className="w-full h-full block cursor-grab active:cursor-grabbing outline-none" />

      {/* Radial Studio Vignette */}
      <div className="absolute inset-0 pointer-events-none bg-radial-vignette opacity-70" />

      {/* Loading Overlay */}
      {loading && (
        <div className="absolute inset-0 z-30 bg-background/80 backdrop-blur-sm flex flex-col items-center justify-center">
          <div className="w-12 h-12 rounded-full border-2 border-primary border-t-transparent animate-spin mb-3" />
          <p className="text-sm font-medium text-foreground tracking-wide">Loading 3D Reconstructed Asset...</p>
        </div>
      )}

      {/* Top Header HUD */}
      <div className="absolute top-4 left-4 z-20 flex items-center space-x-3 bg-surface/90 backdrop-blur-md border border-border px-3.5 py-2 rounded-xl text-xs text-foreground shadow-lg">
        <span className={`w-2.5 h-2.5 rounded-full ${modelUrl ? 'bg-secondary animate-pulse' : 'bg-amber-400'}`} />
        <div className="flex flex-col">
          <div className="flex items-center space-x-2">
            <span className="font-mono font-medium tracking-tight text-white">
              {modelUrl ? modelName : 'Calibration Target (No Model Selected)'}
            </span>
            {!modelUrl && (
              <span className="text-[9px] font-sans font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40 px-1.5 py-0.5 rounded">
                STAGE REFERENCE ONLY — NOT RECONSTRUCTED ASSET
              </span>
            )}
          </div>
          <div className="flex items-center space-x-2 text-foreground-muted font-mono text-[10px] mt-0.5">
            <span>{polyCount.toLocaleString()} Polys</span>
            <span className="text-border">|</span>
            <span>{vertCount.toLocaleString()} Verts</span>
            {!modelUrl && (
              <>
                <span className="text-border">|</span>
                <span className="text-amber-400 font-sans">Awaiting evidence upload &amp; reconstruction</span>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Shading Mode Quick Toggle (Top Right) */}
      <div className="absolute top-4 right-4 z-20 flex items-center space-x-1.5 bg-surface/90 backdrop-blur-md border border-border p-1.5 rounded-xl text-xs shadow-lg">
        <button
          onClick={() => setShadingMode('solid')}
          className={`px-3 py-1.5 rounded-lg transition font-medium flex items-center space-x-1.5 ${
            shadingMode === 'solid'
              ? 'bg-primary text-white shadow-glow-primary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Box className="w-3.5 h-3.5" />
          <span>Solid</span>
        </button>

        <button
          onClick={() => setShadingMode('wireframe')}
          className={`px-3 py-1.5 rounded-lg transition font-medium flex items-center space-x-1.5 ${
            shadingMode === 'wireframe'
              ? 'bg-secondary text-black font-semibold shadow-glow-secondary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          <span>Wireframe</span>
        </button>

        <button
          onClick={() => setShadingMode('normals')}
          className={`px-3 py-1.5 rounded-lg transition font-medium flex items-center space-x-1.5 ${
            shadingMode === 'normals'
              ? 'bg-primary text-white shadow-glow-primary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Compass className="w-3.5 h-3.5" />
          <span>Normals</span>
        </button>

        <button
          onClick={() => setShadingMode('provenance')}
          className={`px-3 py-1.5 rounded-lg transition font-medium flex items-center space-x-1.5 ${
            shadingMode === 'provenance'
              ? 'bg-gradient-to-r from-secondary to-primary text-white font-semibold'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          <span>Provenance</span>
        </button>
      </div>

      {/* Bottom Coordinates HUD */}
      <div className="absolute bottom-4 left-4 z-20 flex items-center space-x-3 bg-surface/80 backdrop-blur border border-border/80 px-3 py-1.5 rounded-lg text-[11px] font-mono text-foreground-muted shadow">
        <span className="text-secondary font-medium">X: {cameraCoords.x}</span>
        <span className="text-primary-light font-medium">Y: {cameraCoords.y}</span>
        <span className="text-foreground-muted font-medium">Z: {cameraCoords.z}</span>
      </div>

      {/* Floating Bottom Studio Dock (Inspired by Reference 1) */}
      <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-20 flex items-center space-x-2 bg-surface/95 backdrop-blur-xl border border-border px-3 py-2 rounded-2xl shadow-2xl">
        {/* Reset Camera */}
        <button
          onClick={handleResetCamera}
          title="Reset View"
          className="p-2 text-foreground-muted hover:text-white hover:bg-surface-elevated rounded-xl transition"
        >
          <RotateCcw className="w-4 h-4" />
        </button>

        <div className="w-[1px] h-4 bg-border" />

        {/* Camera Angles */}
        <button
          onClick={() => applyCameraPreset('perspective')}
          className={`px-2.5 py-1 text-xs rounded-lg transition ${
            cameraPreset === 'perspective' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
          }`}
        >
          Persp
        </button>
        <button
          onClick={() => applyCameraPreset('top')}
          className={`px-2.5 py-1 text-xs rounded-lg transition ${
            cameraPreset === 'top' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
          }`}
        >
          Top
        </button>
        <button
          onClick={() => applyCameraPreset('front')}
          className={`px-2.5 py-1 text-xs rounded-lg transition ${
            cameraPreset === 'front' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
          }`}
        >
          Front
        </button>
        <button
          onClick={() => applyCameraPreset('side')}
          className={`px-2.5 py-1 text-xs rounded-lg transition ${
            cameraPreset === 'side' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
          }`}
        >
          Side
        </button>

        <div className="w-[1px] h-4 bg-border" />

        {/* Grid Toggle */}
        <button
          onClick={toggleGrid}
          title={showGrid ? 'Hide Grid' : 'Show Grid'}
          className={`p-2 rounded-xl transition ${
            showGrid ? 'text-secondary bg-surface-elevated' : 'text-foreground-muted hover:text-white'
          }`}
        >
          <Grid className="w-4 h-4" />
        </button>

        {/* Orbit Arcs Toggle */}
        <button
          onClick={() => setShowOrbitArcs(!showOrbitArcs)}
          title={showOrbitArcs ? 'Hide Camera Orbit Arcs' : 'Show Camera Orbit Arcs'}
          className={`p-2 rounded-xl transition ${
            showOrbitArcs ? 'text-primary-light bg-surface-elevated' : 'text-foreground-muted hover:text-white'
          }`}
        >
          <Compass className="w-4 h-4" />
        </button>

        {/* Take Snapshot */}
        <button
          onClick={handleSnapshot}
          title="Capture High-Res Snapshot"
          className="p-2 text-foreground-muted hover:text-white hover:bg-surface-elevated rounded-xl transition"
        >
          <Download className="w-4 h-4" />
        </button>

        {/* Fullscreen Toggle */}
        <button
          onClick={toggleFullscreen}
          title={isFullscreen ? 'Exit Fullscreen' : 'Enter Fullscreen'}
          className="p-2 text-foreground-muted hover:text-white hover:bg-surface-elevated rounded-xl transition"
        >
          {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
        </button>
      </div>

      {/* Provenance Heatmap Legend (Displayed when mode is 'provenance') */}
      {shadingMode === 'provenance' && (
        <div className="absolute bottom-16 right-4 z-20 bg-surface/95 backdrop-blur-md border border-border p-3 rounded-xl shadow-lg text-xs space-y-2">
          <p className="font-semibold text-white tracking-wide flex items-center space-x-1.5">
            <Activity className="w-3.5 h-3.5 text-secondary" />
            <span>Provenance Heatmap</span>
          </p>
          <div className="flex items-center justify-between space-x-4">
            <div className="flex items-center space-x-2">
              <span className="w-3 h-3 rounded-full bg-secondary" />
              <span className="text-foreground-muted">Observed Evidence</span>
            </div>
            <span className="font-mono text-secondary font-semibold">{observedPercent}%</span>
          </div>
          <div className="flex items-center justify-between space-x-4">
            <div className="flex items-center space-x-2">
              <span className="w-3 h-3 rounded-full bg-primary" />
              <span className="text-foreground-muted">AI Estimated Prior</span>
            </div>
            <span className="font-mono text-primary-light font-semibold">{estimatedPercent}%</span>
          </div>
        </div>
      )}
    </div>
  );
}
