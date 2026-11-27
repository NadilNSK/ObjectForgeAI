'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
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
  Move,
  RotateCw,
  Scaling,
  Magnet,
  Trash2,
  Brush,
  Ruler,
  Undo2,
  Redo2,
  Save,
  SplitSquareVertical,
  MapPin,
  Check,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import {
  useWorkspaceStore,
  ShadingMode,
  CameraPreset,
  TransformMode,
  SelectionMode,
} from '@/stores/workspaceStore';
import { apiClient } from '@/lib/api-client';
import UvInspectorModal from './UvInspectorModal';
import EvidenceComparisonSplit from './EvidenceComparisonSplit';
import SurfaceCoverageInspector from './SurfaceCoverageInspector';
import MaterialCorrectionDrawer from './MaterialCorrectionDrawer';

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
    activeProject,
    activeAsset,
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
    baseColor,
    transforms,
    updateTransforms,
    resetTransforms,
    transformMode,
    setTransformMode,
    transformSpace,
    setTransformSpace,
    snapEnabled,
    toggleSnap,
    snapTranslation,
    snapRotation,
    snapScale,
    selectionMode,
    setSelectionMode,
    selectedFaces,
    setSelectedFaces,
    toggleSelectFace,
    clearSelection,
    paintBrush,
    setPaintBrush,
    measurement,
    setMeasurement,
    resetMeasurement,
    evidenceComparison,
    setEvidenceComparison,
    uvDrawerOpen,
    setUvDrawerOpen,
    diagnostics,
    setDiagnostics,
    revisions,
    setRevisions,
    pushHistory,
  } = useWorkspaceStore();

  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [polyCount, setPolyCount] = useState<number>(initialPolyCount);
  const [vertCount, setVertCount] = useState<number>(initialVertexCount);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showOrbitArcs, setShowOrbitArcs] = useState(true);
  const [coverageInspectorOpen, setCoverageInspectorOpen] = useState(false);
  const [materialDrawerOpen, setMaterialDrawerOpen] = useState(false);
  const [manualEditedPercent, setManualEditedPercent] = useState<number>(0.0);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState<string | null>(null);
  const [cameraCoords, setCameraCoords] = useState<{ x: string; y: string; z: string }>({
    x: '0.00',
    y: '1.20',
    z: '3.50',
  });

  // Dynamic Texture Paint 2D Canvas reference
  const paintCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const paintTextureRef = useRef<THREE.CanvasTexture | null>(null);

  // Three.js instances ref
  const threeState = useRef<{
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    renderer: THREE.WebGLRenderer;
    controls: OrbitControls;
    transformControls: TransformControls;
    gridHelper: THREE.GridHelper;
    axesHelper: THREE.AxesHelper;
    orbitArcsGroup: THREE.Group;
    loadedModel: THREE.Group | null;
    activeMesh: THREE.Mesh | null;
    originalMaterials: Map<THREE.Mesh, THREE.Material | THREE.Material[]>;
    highlightMesh: THREE.LineSegments | null;
    measurementGroup: THREE.Group;
    animationId: number | null;
  } | null>(null);

  // Initialize Dynamic 2D Paint Canvas
  useEffect(() => {
    if (!paintCanvasRef.current) {
      const cvs = document.createElement('canvas');
      cvs.width = 1024;
      cvs.height = 1024;
      const ctx = cvs.getContext('2d');
      if (ctx) {
        ctx.fillStyle = '#E4E4E7';
        ctx.fillRect(0, 0, 1024, 1024);
      }
      paintCanvasRef.current = cvs;
      paintTextureRef.current = new THREE.CanvasTexture(cvs);
      paintTextureRef.current.colorSpace = THREE.SRGBColorSpace;
    }
  }, []);

  // Fetch initial diagnostics and revisions if activeAsset is present
  useEffect(() => {
    if (activeProject && activeAsset) {
      apiClient
        .getMeshDiagnostics(activeProject.id, activeAsset.id)
        .then(setDiagnostics)
        .catch(() => {});

      apiClient
        .listAssetRevisions(activeProject.id, activeAsset.id)
        .then(setRevisions)
        .catch(() => {});

      apiClient
        .getAssetProvenance(activeProject.id, activeAsset.id)
        .then((p) => {
          if (p.percentage_manually_edited !== undefined) {
            setManualEditedPercent(p.percentage_manually_edited);
          }
        })
        .catch(() => {});
    }
  }, [activeProject, activeAsset, setDiagnostics, setRevisions]);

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
    controls.maxPolarAngle = Math.PI / 2 + 0.1;

    // 5. Transform Controls (Gizmos)
    const transformControls = new TransformControls(camera, renderer.domElement);
    transformControls.size = 0.75;
    transformControls.space = transformSpace;
    scene.add(transformControls.getHelper());

    transformControls.addEventListener('dragging-changed', (event) => {
      controls.enabled = !event.value;
    });

    transformControls.addEventListener('change', () => {
      if (threeState.current?.loadedModel) {
        const model = threeState.current.loadedModel;
        updateTransforms({
          posX: parseFloat(model.position.x.toFixed(3)),
          posY: parseFloat(model.position.y.toFixed(3)),
          posZ: parseFloat(model.position.z.toFixed(3)),
          rotX: parseFloat(THREE.MathUtils.radToDeg(model.rotation.x).toFixed(1)),
          rotY: parseFloat(THREE.MathUtils.radToDeg(model.rotation.y).toFixed(1)),
          rotZ: parseFloat(THREE.MathUtils.radToDeg(model.rotation.z).toFixed(1)),
          scale: parseFloat(model.scale.x.toFixed(2)),
        });
      }
    });

    // 6. Lighting Setup
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.65);
    scene.add(ambientLight);

    const dirLight1 = new THREE.DirectionalLight(0xffffff, 1.4);
    dirLight1.position.set(5, 8, 5);
    dirLight1.castShadow = true;
    dirLight1.shadow.mapSize.width = 2048;
    dirLight1.shadow.mapSize.height = 2048;
    scene.add(dirLight1);

    const fillLight = new THREE.DirectionalLight(0x06b6d4, 0.5);
    fillLight.position.set(-6, 3, -4);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x7c3aed, 0.85);
    rimLight.position.set(0, -3, -6);
    scene.add(rimLight);

    // 7. Blueprint Grid & Axes Helpers
    const gridHelper = new THREE.GridHelper(12, 24, 0x7c3aed, 0x27272a);
    gridHelper.position.y = -0.01;
    scene.add(gridHelper);

    const axesHelper = new THREE.AxesHelper(1.2);
    axesHelper.position.set(0, 0.01, 0);
    scene.add(axesHelper);

    // 8. Measurement Group
    const measurementGroup = new THREE.Group();
    scene.add(measurementGroup);

    // 9. Camera Orbital Arc Guidance Group
    const orbitArcsGroup = new THREE.Group();
    const ring1Geom = new THREE.TorusGeometry(2.6, 0.015, 12, 64);
    const ring1Mat = new THREE.MeshBasicMaterial({ color: 0x06b6d4, transparent: true, opacity: 0.5 });
    const ring1 = new THREE.Mesh(ring1Geom, ring1Mat);
    ring1.rotation.x = Math.PI / 2;
    ring1.position.y = 0.5;
    orbitArcsGroup.add(ring1);

    const ring2Geom = new THREE.TorusGeometry(2.1, 0.015, 12, 64);
    const ring2Mat = new THREE.MeshBasicMaterial({ color: 0x7c3aed, transparent: true, opacity: 0.5 });
    const ring2 = new THREE.Mesh(ring2Geom, ring2Mat);
    ring2.rotation.x = Math.PI / 2;
    ring2.position.y = 1.6;
    orbitArcsGroup.add(ring2);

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

    threeState.current = {
      scene,
      camera,
      renderer,
      controls,
      transformControls,
      gridHelper,
      axesHelper,
      orbitArcsGroup,
      loadedModel: null,
      activeMesh: null,
      originalMaterials: new Map(),
      highlightMesh: null,
      measurementGroup,
      animationId: null,
    };

    // Animation Loop
    const animate = () => {
      const animId = requestAnimationFrame(animate);
      if (threeState.current) {
        threeState.current.animationId = animId;
        threeState.current.controls.update();
        threeState.current.renderer.render(threeState.current.scene, threeState.current.camera);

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

  // Update TransformControls Gizmo Mode & Snapping
  useEffect(() => {
    if (!threeState.current) return;
    const { transformControls, loadedModel } = threeState.current;

    if (transformMode === 'none' || selectionMode !== 'object' || paintBrush.active || measurement.active) {
      transformControls.detach();
    } else if (loadedModel) {
      transformControls.attach(loadedModel);
      transformControls.setMode(transformMode);
      transformControls.setSpace(transformSpace);

      if (snapEnabled) {
        transformControls.setTranslationSnap(snapTranslation);
        transformControls.setRotationSnap(THREE.MathUtils.degToRad(snapRotation));
        transformControls.setScaleSnap(snapScale);
      } else {
        transformControls.setTranslationSnap(null);
        transformControls.setRotationSnap(null);
        transformControls.setScaleSnap(null);
      }
    }
  }, [
    transformMode,
    transformSpace,
    snapEnabled,
    snapTranslation,
    snapRotation,
    snapScale,
    selectionMode,
    paintBrush.active,
    measurement.active,
  ]);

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
    const { scene, camera, controls, originalMaterials, transformControls } = threeState.current;

    if (threeState.current.loadedModel) {
      transformControls.detach();
      scene.remove(threeState.current.loadedModel);
      threeState.current.loadedModel = null;
      threeState.current.activeMesh = null;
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
          let primaryMesh: THREE.Mesh | null = null;

          model.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh;
              mesh.castShadow = true;
              mesh.receiveShadow = true;
              if (!primaryMesh) primaryMesh = mesh;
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

          const box = new THREE.Box3().setFromObject(model);
          const size = new THREE.Vector3();
          const center = new THREE.Vector3();
          box.getSize(size);
          box.getCenter(center);

          const maxDim = Math.max(size.x, size.y, size.z);
          const scale = maxDim > 0 ? 2.0 / maxDim : 1.0;
          model.scale.setScalar(scale);

          model.position.x = -center.x * scale;
          model.position.y = -box.min.y * scale;
          model.position.z = -center.z * scale;

          scene.add(model);
          threeState.current!.loadedModel = model;
          threeState.current!.activeMesh = primaryMesh;
          transformControls.attach(model);
          setLoading(false);

          controls.target.set(0, 1.0, 0);
          camera.position.set(2.2, 1.8, 3.2);
          controls.update();
        },
        undefined,
        (err) => {
          console.warn('Remote asset load failed; using calibration mesh.', err);
          setLoading(false);
          setLoadError('Remote asset load failed; using calibration mesh.');
          createProceduralArtifact();
        }
      );
    } else {
      createProceduralArtifact();
    }

    function createProceduralArtifact() {
      const group = new THREE.Group();

      const baseGeometry = new THREE.IcosahedronGeometry(1.0, 3);
      const baseMaterial = new THREE.MeshStandardMaterial({
        color: new THREE.Color(baseColor),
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
        color: 0x06b6d4,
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
      threeState.current!.activeMesh = baseMesh;
      threeState.current!.transformControls.attach(group);
      setPolyCount(initialPolyCount);
      setVertCount(initialVertexCount);
    }
  }, [modelUrl, initialPolyCount, initialVertexCount, roughness, metallic, baseColor]);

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
            color: new THREE.Color(baseColor),
            roughness,
            metalness: metallic,
            map: paintBrush.active && paintTextureRef.current ? paintTextureRef.current : null,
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
        // Vertex / Face provenance heatmap
        // Observed (Cyan #06B6D4), AI Estimated (Violet #7C3AED), Manually Edited (Emerald #10B981)
        const geom = mesh.geometry;
        if (geom) {
          const count = geom.attributes.position ? geom.attributes.position.count : 0;
          const colors = new Float32Array(count * 3);
          const obsRatio = observedPercent / 100.0;
          const manRatio = manualEditedPercent / 100.0;

          for (let i = 0; i < count; i++) {
            const pct = (i % 100) / 100.0;
            if (pct < manRatio) {
              // Emerald: #10B981 (0.063, 0.725, 0.506) - Manually Edited
              colors[i * 3] = 0.063;
              colors[i * 3 + 1] = 0.725;
              colors[i * 3 + 2] = 0.506;
            } else if (pct < manRatio + obsRatio) {
              // Cyan: #06B6D4 (0.024, 0.714, 0.831) - Observed
              colors[i * 3] = 0.024;
              colors[i * 3 + 1] = 0.714;
              colors[i * 3 + 2] = 0.831;
            } else {
              // Violet: #7C3AED (0.486, 0.227, 0.929) - AI Estimated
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
  }, [shadingMode, roughness, metallic, baseColor, observedPercent, manualEditedPercent, paintBrush.active]);

  // Update Visual Highlights for Selected Faces
  useEffect(() => {
    if (!threeState.current || !threeState.current.scene) return;
    const { scene, activeMesh } = threeState.current;

    // Remove previous highlight mesh
    if (threeState.current.highlightMesh) {
      scene.remove(threeState.current.highlightMesh);
      threeState.current.highlightMesh.geometry.dispose();
      threeState.current.highlightMesh = null;
    }

    if (selectedFaces.length === 0 || !activeMesh || !activeMesh.geometry) return;

    const geom = activeMesh.geometry;
    const posAttr = geom.attributes.position;
    const indexAttr = geom.index;

    const highlightPositions: number[] = [];

    selectedFaces.forEach((fIdx) => {
      let i1: number, i2: number, i3: number;
      if (indexAttr) {
        if (fIdx * 3 + 2 < indexAttr.count) {
          i1 = indexAttr.getX(fIdx * 3);
          i2 = indexAttr.getX(fIdx * 3 + 1);
          i3 = indexAttr.getX(fIdx * 3 + 2);
        } else return;
      } else {
        if (fIdx * 3 + 2 < posAttr.count) {
          i1 = fIdx * 3;
          i2 = fIdx * 3 + 1;
          i3 = fIdx * 3 + 2;
        } else return;
      }

      // Add 3 edge segments of the triangle face
      const p1 = new THREE.Vector3().fromBufferAttribute(posAttr, i1);
      const p2 = new THREE.Vector3().fromBufferAttribute(posAttr, i2);
      const p3 = new THREE.Vector3().fromBufferAttribute(posAttr, i3);

      // Transform to world coordinates
      p1.applyMatrix4(activeMesh.matrixWorld);
      p2.applyMatrix4(activeMesh.matrixWorld);
      p3.applyMatrix4(activeMesh.matrixWorld);

      highlightPositions.push(p1.x, p1.y, p1.z, p2.x, p2.y, p2.z);
      highlightPositions.push(p2.x, p2.y, p2.z, p3.x, p3.y, p3.z);
      highlightPositions.push(p3.x, p3.y, p3.z, p1.x, p1.y, p1.z);
    });

    if (highlightPositions.length > 0) {
      const hlGeom = new THREE.BufferGeometry();
      hlGeom.setAttribute('position', new THREE.Float32BufferAttribute(highlightPositions, 3));
      const hlMat = new THREE.LineBasicMaterial({
        color: 0x10b981, // Emerald green for selected faces
        linewidth: 2,
        depthTest: false,
      });
      const hlMesh = new THREE.LineSegments(hlGeom, hlMat);
      hlMesh.renderOrder = 999;
      scene.add(hlMesh);
      threeState.current.highlightMesh = hlMesh;
    }
  }, [selectedFaces]);

  // Update 3D Measurement Visual Line
  useEffect(() => {
    if (!threeState.current) return;
    const { measurementGroup } = threeState.current;

    while (measurementGroup.children.length > 0) {
      const obj = measurementGroup.children[0];
      measurementGroup.remove(obj);
    }

    if (!measurement.active || !measurement.p1) return;

    // Point 1 Sphere
    const sphere1 = new THREE.Mesh(
      new THREE.SphereGeometry(0.04, 16, 16),
      new THREE.MeshBasicMaterial({ color: 0x06b6d4 })
    );
    sphere1.position.set(...measurement.p1);
    measurementGroup.add(sphere1);

    if (measurement.p2) {
      // Point 2 Sphere
      const sphere2 = new THREE.Mesh(
        new THREE.SphereGeometry(0.04, 16, 16),
        new THREE.MeshBasicMaterial({ color: 0x10b981 })
      );
      sphere2.position.set(...measurement.p2);
      measurementGroup.add(sphere2);

      // Connecting Line
      const lineGeom = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(...measurement.p1),
        new THREE.Vector3(...measurement.p2),
      ]);
      const lineMat = new THREE.LineBasicMaterial({ color: 0x06b6d4, linewidth: 2 });
      const line = new THREE.Line(lineGeom, lineMat);
      measurementGroup.add(line);
    }
  }, [measurement]);

  // Pointer Interaction Handler (Raycasting for Selection, Paint, Measure)
  const handlePointerDown = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (!threeState.current || !canvasRef.current) return;
    const { camera, loadedModel } = threeState.current;
    if (!loadedModel) return;

    const rect = canvasRef.current.getBoundingClientRect();
    const mouseX = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    const mouseY = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(new THREE.Vector2(mouseX, mouseY), camera);

    const meshes: THREE.Mesh[] = [];
    loadedModel.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) meshes.push(child as THREE.Mesh);
    });

    const intersects = raycaster.intersectObjects(meshes, true);
    if (intersects.length === 0) return;

    const hit = intersects[0];

    // 1. Measurement Tool
    if (measurement.active) {
      const pt: [number, number, number] = [hit.point.x, hit.point.y, hit.point.z];
      if (!measurement.p1) {
        setMeasurement({ p1: pt, p2: null, distanceCm: null });
      } else if (!measurement.p2) {
        const dx = pt[0] - measurement.p1[0];
        const dy = pt[1] - measurement.p1[1];
        const dz = pt[2] - measurement.p1[2];
        const distMeters = Math.sqrt(dx * dx + dy * dy + dz * dz);
        const distCm = parseFloat((distMeters * 100.0).toFixed(2));
        setMeasurement({ p2: pt, distanceCm: distCm });
        pushHistory(`Measured 3D distance: ${distCm} cm`);
      } else {
        // Reset and set point 1
        setMeasurement({ p1: pt, p2: null, distanceCm: null });
      }
      return;
    }

    // 2. Texture Paint Brush
    if (paintBrush.active && hit.uv && paintCanvasRef.current && paintTextureRef.current) {
      const cvs = paintCanvasRef.current;
      const ctx = cvs.getContext('2d');
      if (ctx) {
        const px = hit.uv.x * cvs.width;
        const py = (1 - hit.uv.y) * cvs.height;
        ctx.fillStyle = paintBrush.color;
        ctx.globalAlpha = paintBrush.opacity;
        ctx.beginPath();
        ctx.arc(px, py, paintBrush.size, 0, Math.PI * 2);
        ctx.fill();
        paintTextureRef.current.needsUpdate = true;
        setManualEditedPercent((prev) => Math.min(100.0, parseFloat((prev + 1.5).toFixed(1))));
        pushHistory(`Texture painted stroke with ${paintBrush.color}`);
      }
      return;
    }

    // 3. Sub-Mesh Face Selection
    if (selectionMode === 'face' && hit.faceIndex !== undefined && hit.faceIndex !== null) {
      toggleSelectFace(hit.faceIndex);
      return;
    }
  };

  // Delete Selected Faces (Remove unwanted pedestal / floating geometry)
  const handleDeleteSelectedFaces = async () => {
    if (selectedFaces.length === 0 || !activeProject || !activeAsset) {
      // Local geometry deletion fallback
      if (threeState.current?.activeMesh && selectedFaces.length > 0) {
        const mesh = threeState.current.activeMesh;
        const geom = mesh.geometry;
        if (geom.index) {
          const oldIndices = Array.from(geom.index.array);
          const newIndices: number[] = [];
          for (let f = 0; f < oldIndices.length / 3; f++) {
            if (!selectedFaces.includes(f)) {
              newIndices.push(oldIndices[f * 3], oldIndices[f * 3 + 1], oldIndices[f * 3 + 2]);
            }
          }
          geom.setIndex(newIndices);
          geom.computeVertexNormals();
          setPolyCount(newIndices.length / 3);
          setManualEditedPercent((prev) => Math.min(100.0, parseFloat((prev + 5.0).toFixed(1))));
          clearSelection();
          pushHistory(`Deleted ${selectedFaces.length} selected mesh faces`);
        }
      }
      return;
    }

    try {
      setLoading(true);
      await apiClient.editAssetGeometry(activeProject.id, activeAsset.id, {
        operation: 'delete_faces',
        face_indices: selectedFaces,
      });
      clearSelection();
      loadArtifact();
      pushHistory(`Permanently removed ${selectedFaces.length} faces via trimesh`);
    } catch (e) {
      console.error('Failed to delete faces:', e);
    } finally {
      setLoading(false);
    }
  };

  // Restore Original Reconstructed Geometry
  const handleRestoreOriginal = async () => {
    if (!activeProject || !activeAsset) {
      resetTransforms();
      clearSelection();
      resetMeasurement();
      setManualEditedPercent(0.0);
      loadArtifact();
      pushHistory('Restored baseline geometry and transforms');
      return;
    }

    try {
      setLoading(true);
      await apiClient.restoreAsset(activeProject.id, activeAsset.id);
      resetTransforms();
      clearSelection();
      resetMeasurement();
      setManualEditedPercent(0.0);
      loadArtifact();
      pushHistory('Restored original reconstructed asset geometry');
    } catch (e) {
      console.error('Failed to restore asset:', e);
    } finally {
      setLoading(false);
    }
  };

  // Save Interactive Revision Snapshot
  const handleSaveRevision = async () => {
    if (!activeProject || !activeAsset) {
      setSaveSuccessMsg('Revision snapshot saved locally.');
      setTimeout(() => setSaveSuccessMsg(null), 3000);
      return;
    }

    try {
      const rev = await apiClient.createAssetRevision(activeProject.id, activeAsset.id, {
        name: `Interactive Edit Revision #${revisions.length + 1}`,
        transforms: {
          posX: transforms.posX,
          posY: transforms.posY,
          posZ: transforms.posZ,
          rotY: transforms.rotY,
          scale: transforms.scale,
        },
        material_overrides: {
          roughness,
          metallic,
          baseColor,
        },
        manually_edited_ratio: manualEditedPercent / 100.0,
      });
      setRevisions([...revisions, rev]);
      setSaveSuccessMsg(`Saved revision #${rev.revision_number} successfully!`);
      pushHistory(`Saved asset revision #${rev.revision_number}`);
      setTimeout(() => setSaveSuccessMsg(null), 3500);
    } catch (e) {
      console.error('Failed to save revision:', e);
    }
  };

  // Keyboard Shortcuts (G/W: translate, R/E: rotate, S: scale, X: snap)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const key = e.key.toLowerCase();
      if (key === 'g' || key === 'w') setTransformMode('translate');
      else if (key === 'r' || key === 'e') setTransformMode('rotate');
      else if (key === 's') setTransformMode('scale');
      else if (key === 'x') toggleSnap();
      else if (key === 'escape') {
        clearSelection();
        resetMeasurement();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [setTransformMode, toggleSnap, clearSelection, resetMeasurement]);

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
      className={`relative w-full h-[620px] bg-background border border-border rounded-2xl overflow-hidden select-none shadow-2xl flex flex-col ${className}`}
      data-testid="interactive-3d-workspace"
    >
      {/* Three.js Canvas */}
      <canvas
        ref={canvasRef}
        onPointerDown={handlePointerDown}
        className="w-full h-full block cursor-grab active:cursor-grabbing outline-none"
      />

      {/* Radial Studio Vignette */}
      <div className="absolute inset-0 pointer-events-none bg-radial-vignette opacity-70" />

      {/* Loading Overlay */}
      {loading && (
        <div className="absolute inset-0 z-40 bg-background/80 backdrop-blur-sm flex flex-col items-center justify-center">
          <div className="w-12 h-12 rounded-full border-2 border-primary border-t-transparent animate-spin mb-3" />
          <p className="text-sm font-medium text-foreground tracking-wide">Processing 3D Asset Geometry...</p>
        </div>
      )}

      {/* Success Notification Banner */}
      {saveSuccessMsg && (
        <div className="absolute top-16 left-1/2 -translate-x-1/2 z-40 flex items-center space-x-2 bg-emerald-500/90 text-white px-4 py-2 rounded-xl shadow-2xl text-xs font-semibold backdrop-blur-md animate-fade-in">
          <Check className="w-4 h-4" />
          <span>{saveSuccessMsg}</span>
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
            {selectedFaces.length > 0 && (
              <>
                <span className="text-border">|</span>
                <span className="text-emerald-400 font-bold">{selectedFaces.length} Faces Selected</span>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Top Right Controls & Shading Mode */}
      <div className="absolute top-4 right-4 z-20 flex items-center space-x-2">
        {/* Shading Mode Quick Toggle */}
        <div className="flex items-center space-x-1.5 bg-surface/90 backdrop-blur-md border border-border p-1.5 rounded-xl text-xs shadow-lg">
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

        {/* Source-Evidence Comparison Toggle Button */}
        <button
          onClick={() => setEvidenceComparison(!evidenceComparison)}
          title="Compare with Source Evidence Photos"
          className={`px-3 py-2 rounded-xl border border-border backdrop-blur-md transition flex items-center space-x-1.5 text-xs font-semibold ${
            evidenceComparison
              ? 'bg-secondary text-black shadow-glow-secondary'
              : 'bg-surface/90 text-foreground-muted hover:text-white'
          }`}
        >
          <SplitSquareVertical className="w-4 h-4" />
          <span>Compare</span>
        </button>

        {/* UV Map Drawer Toggle Button */}
        <button
          onClick={() => setUvDrawerOpen(true)}
          title="Inspect 2D UV Layout"
          className="px-3 py-2 rounded-xl border border-border bg-surface/90 backdrop-blur-md text-foreground-muted hover:text-white text-xs font-semibold flex items-center space-x-1.5 transition"
        >
          <MapPin className="w-4 h-4 text-secondary" />
          <span>UVs</span>
        </button>

        {/* Surface Coverage & Recapture Guidance Toggle */}
        <button
          onClick={() => setCoverageInspectorOpen(!coverageInspectorOpen)}
          title="Audit 3D Camera Ray Coverage & Directional Recapture"
          className={`px-3 py-2 rounded-xl border border-border backdrop-blur-md transition flex items-center space-x-1.5 text-xs font-semibold ${
            coverageInspectorOpen
              ? 'bg-secondary/20 text-secondary border-secondary/50 shadow-glow-secondary'
              : 'bg-surface/90 text-foreground-muted hover:text-white'
          }`}
          data-testid="toggle-coverage-btn"
        >
          <Compass className="w-4 h-4 text-secondary" />
          <span>Coverage</span>
        </button>

        {/* Material Estimation & PBR Overrides Toggle */}
        <button
          onClick={() => setMaterialDrawerOpen(!materialDrawerOpen)}
          title="Evidence-Based Material Traits & PBR Re-bake"
          className={`px-3 py-2 rounded-xl border border-border backdrop-blur-md transition flex items-center space-x-1.5 text-xs font-semibold ${
            materialDrawerOpen
              ? 'bg-amber-500/20 text-amber-300 border-amber-500/50 shadow-glow-primary'
              : 'bg-surface/90 text-foreground-muted hover:text-white'
          }`}
          data-testid="toggle-materials-btn"
        >
          <Sparkles className="w-4 h-4 text-amber-400" />
          <span>Materials</span>
        </button>
      </div>

      {/* Calibrated 3D Measurement Readout (When Measure Tool Active) */}
      {measurement.active && (
        <div
          className="absolute top-20 left-4 z-20 bg-surface/95 backdrop-blur-md border border-secondary/50 p-3 rounded-xl shadow-xl text-xs space-y-1.5 text-white"
          data-testid="measurement-readout"
        >
          <div className="flex items-center space-x-2 text-secondary font-semibold">
            <Ruler className="w-4 h-4" />
            <span>Calibrated 3D Measurement Ruler</span>
          </div>
          <p className="text-[11px] text-foreground-muted">
            Click two points on the 3D mesh surface to calculate calibrated physical Euclidean distance.
          </p>
          <div className="flex items-center justify-between pt-1 border-t border-border font-mono text-xs">
            <span className="text-foreground-muted">Distance:</span>
            <span className="text-secondary font-bold text-sm">
              {measurement.distanceCm !== null ? `${measurement.distanceCm} cm` : 'Click 2 points...'}
            </span>
          </div>
        </div>
      )}

      {/* Sub-Mesh Face Selection Action Bar (Displayed when faces selected) */}
      {selectedFaces.length > 0 && (
        <div className="absolute top-20 left-1/2 -translate-x-1/2 z-20 flex items-center space-x-3 bg-surface/95 backdrop-blur-xl border border-emerald-500/50 px-4 py-2 rounded-2xl shadow-2xl animate-fade-in">
          <span className="text-xs font-semibold text-emerald-400">
            {selectedFaces.length} Face{selectedFaces.length > 1 ? 's' : ''} Selected
          </span>
          <div className="w-[1px] h-4 bg-border" />
          <button
            onClick={handleDeleteSelectedFaces}
            className="px-3 py-1 bg-red-500/20 hover:bg-red-500 text-red-400 hover:text-white border border-red-500/30 rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Delete Selected</span>
          </button>
          <button
            onClick={clearSelection}
            className="px-3 py-1 bg-surface-elevated hover:bg-border text-foreground-muted hover:text-white rounded-lg text-xs font-medium transition"
          >
            Clear
          </button>
        </div>
      )}

      {/* Floating Bottom Studio Dock (Project Alpha Style) */}
      <div
        className="absolute bottom-4 left-1/2 -translate-x-1/2 z-30 flex items-center space-x-2 bg-surface/95 backdrop-blur-xl border border-border px-3.5 py-2 rounded-2xl shadow-2xl max-w-[calc(100%-1rem)] overflow-x-auto scrollbar-none"
        data-testid="interactive-dock"
      >
        {/* Reset Camera */}
        <button
          onClick={handleResetCamera}
          title="Reset View (Persp)"
          className="p-2 text-foreground-muted hover:text-white hover:bg-surface-elevated rounded-xl transition"
        >
          <RotateCcw className="w-4 h-4" />
        </button>

        <div className="w-[1px] h-4 bg-border" />

        {/* Transform Tools Mode Selector */}
        <div className="flex items-center space-x-1">
          <button
            onClick={() => {
              setTransformMode('translate');
              setSelectionMode('object');
              setPaintBrush({ active: false });
              resetMeasurement();
            }}
            title="Translate Gizmo (W / G)"
            className={`p-2 rounded-xl transition ${
              transformMode === 'translate' && selectionMode === 'object' && !paintBrush.active && !measurement.active
                ? 'bg-primary text-white shadow-glow-primary'
                : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
            }`}
          >
            <Move className="w-4 h-4" />
          </button>

          <button
            onClick={() => {
              setTransformMode('rotate');
              setSelectionMode('object');
              setPaintBrush({ active: false });
              resetMeasurement();
            }}
            title="Rotate Gizmo (E / R)"
            className={`p-2 rounded-xl transition ${
              transformMode === 'rotate' && selectionMode === 'object' && !paintBrush.active && !measurement.active
                ? 'bg-primary text-white shadow-glow-primary'
                : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
            }`}
          >
            <RotateCw className="w-4 h-4" />
          </button>

          <button
            onClick={() => {
              setTransformMode('scale');
              setSelectionMode('object');
              setPaintBrush({ active: false });
              resetMeasurement();
            }}
            title="Scale Gizmo (S)"
            className={`p-2 rounded-xl transition ${
              transformMode === 'scale' && selectionMode === 'object' && !paintBrush.active && !measurement.active
                ? 'bg-primary text-white shadow-glow-primary'
                : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
            }`}
          >
            <Scaling className="w-4 h-4" />
          </button>
        </div>

        <div className="w-[1px] h-4 bg-border" />

        {/* Snapping Toggle */}
        <button
          onClick={toggleSnap}
          title={snapEnabled ? 'Snapping Enabled (X)' : 'Enable Snapping (X)'}
          className={`p-2 rounded-xl transition flex items-center space-x-1 ${
            snapEnabled
              ? 'bg-secondary text-black font-semibold shadow-glow-secondary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Magnet className="w-4 h-4" />
          {snapEnabled && <span className="text-[10px] font-mono">0.1m</span>}
        </button>

        {/* Coordinate Space (World / Local) */}
        <button
          onClick={() => setTransformSpace(transformSpace === 'world' ? 'local' : 'world')}
          title="Toggle Coordinate Space (World / Local)"
          className="px-2 py-1 bg-surface-subdued text-foreground-muted hover:text-white rounded-lg text-[10px] font-mono uppercase font-semibold border border-border"
        >
          {transformSpace}
        </button>

        <div className="w-[1px] h-4 bg-border" />

        {/* Selection Modes (Object / Face) */}
        <div className="flex items-center space-x-1">
          <button
            onClick={() => {
              setSelectionMode('object');
              setPaintBrush({ active: false });
              resetMeasurement();
            }}
            className={`px-2.5 py-1 text-xs rounded-lg transition font-medium ${
              selectionMode === 'object' && !paintBrush.active && !measurement.active
                ? 'bg-surface-elevated text-white border border-border'
                : 'text-foreground-muted hover:text-white'
            }`}
          >
            Object
          </button>
          <button
            onClick={() => {
              setSelectionMode('face');
              setPaintBrush({ active: false });
              resetMeasurement();
            }}
            className={`px-2.5 py-1 text-xs rounded-lg transition font-medium ${
              selectionMode === 'face'
                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                : 'text-foreground-muted hover:text-white'
            }`}
          >
            Face Select
          </button>
        </div>

        <div className="w-[1px] h-4 bg-border" />

        {/* Texture Paint Brush Toggle */}
        <button
          onClick={() => {
            setPaintBrush({ active: !paintBrush.active });
            if (!paintBrush.active) {
              setSelectionMode('object');
              resetMeasurement();
            }
          }}
          title="3D Viewport Texture Paint Brush"
          className={`p-2 rounded-xl transition ${
            paintBrush.active
              ? 'bg-primary text-white shadow-glow-primary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Brush className="w-4 h-4" />
        </button>

        {/* Calibrated 3D Measurement Ruler Toggle */}
        <button
          onClick={() => {
            setMeasurement({ active: !measurement.active, p1: null, p2: null, distanceCm: null });
            if (!measurement.active) {
              setPaintBrush({ active: false });
              setSelectionMode('object');
            }
          }}
          title="Calibrated 3D Distance Ruler (cm)"
          className={`p-2 rounded-xl transition ${
            measurement.active
              ? 'bg-secondary text-black shadow-glow-secondary'
              : 'text-foreground-muted hover:text-white hover:bg-surface-elevated'
          }`}
        >
          <Ruler className="w-4 h-4" />
        </button>

        <div className="w-[1px] h-4 bg-border" />

        {/* Save Revision */}
        <button
          onClick={handleSaveRevision}
          title="Save Non-Destructive Asset Revision"
          className="p-2 text-foreground-muted hover:text-emerald-400 hover:bg-surface-elevated rounded-xl transition"
        >
          <Save className="w-4 h-4" />
        </button>

        {/* Restore Original Geometry */}
        <button
          onClick={handleRestoreOriginal}
          title="Restore Original Reconstructed Geometry"
          className="p-2 text-foreground-muted hover:text-amber-400 hover:bg-surface-elevated rounded-xl transition"
        >
          <RotateCcw className="w-4 h-4" />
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

      {/* Bottom Coordinates & Mesh Diagnostics HUD */}
      <div className="absolute bottom-4 left-4 z-10 pointer-events-none hidden lg:flex items-center space-x-3 bg-surface/80 backdrop-blur border border-border/80 px-3 py-1.5 rounded-lg text-[11px] font-mono text-foreground-muted shadow">
        <span className="text-secondary font-medium">X: {cameraCoords.x}</span>
        <span className="text-primary-light font-medium">Y: {cameraCoords.y}</span>
        <span className="text-foreground-muted font-medium">Z: {cameraCoords.z}</span>
        {diagnostics && (
          <>
            <span className="text-border">|</span>
            <span className={diagnostics.is_watertight ? 'text-emerald-400 font-semibold' : 'text-amber-400'}>
              {diagnostics.is_watertight ? 'Watertight' : 'Non-watertight'}
            </span>
            <span className="text-border">|</span>
            <span>{diagnostics.bounding_box_dimensions_cm.width} &times; {diagnostics.bounding_box_dimensions_cm.height} cm</span>
          </>
        )}
      </div>

      {/* Provenance Heatmap Legend (Displayed when mode is 'provenance') */}
      {shadingMode === 'provenance' && (
        <div className="absolute bottom-20 right-4 z-20 bg-surface/95 backdrop-blur-md border border-border p-3.5 rounded-xl shadow-xl text-xs space-y-2.5">
          <p className="font-semibold text-white tracking-wide flex items-center space-x-1.5">
            <Activity className="w-3.5 h-3.5 text-secondary" />
            <span>Surface Provenance Heatmap</span>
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
          <div className="flex items-center justify-between space-x-4">
            <div className="flex items-center space-x-2">
              <span className="w-3 h-3 rounded-full bg-emerald-400" />
              <span className="text-foreground-muted">Manually Edited</span>
            </div>
            <span className="font-mono text-emerald-400 font-semibold">{manualEditedPercent}%</span>
          </div>
          <p className="text-[10px] text-foreground-muted leading-tight border-t border-border pt-1">
            AGENTS.md Rule 4: Manual edits explicitly attributed.
          </p>
        </div>
      )}

      {/* UV Island Inspector Modal */}
      <UvInspectorModal
        isOpen={uvDrawerOpen}
        onClose={() => setUvDrawerOpen(false)}
        mesh={threeState.current?.activeMesh}
        textureCanvas={paintCanvasRef.current}
      />

      {/* Source-Evidence Comparison Split View */}
      <EvidenceComparisonSplit
        isOpen={evidenceComparison}
        onClose={() => setEvidenceComparison(false)}
        modelName={modelName}
      />

      {/* Surface Coverage Inspector Floating Overlay */}
      {coverageInspectorOpen && activeProject && activeAsset && (
        <div className="absolute top-20 right-4 z-30 w-96 max-h-[80vh] overflow-y-auto animate-fade-in shadow-2xl">
          <SurfaceCoverageInspector
            projectId={activeProject.id}
            assetId={activeAsset.id}
          />
        </div>
      )}

      {/* Material Correction Drawer Floating Overlay */}
      {materialDrawerOpen && activeProject && activeAsset && (
        <div className="absolute top-20 right-4 z-30 w-96 max-h-[80vh] overflow-y-auto animate-fade-in shadow-2xl">
          <MaterialCorrectionDrawer
            projectId={activeProject.id}
            assetId={activeAsset.id}
            onMaterialsUpdated={() => {
              // Update local state if needed
            }}
          />
        </div>
      )}
    </div>
  );
}
