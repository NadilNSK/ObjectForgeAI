import { create } from 'zustand';
import { ProjectSummary, AssetRecord, EvidenceItem, MeshDiagnostics, AssetRevision } from '@/lib/api-client';

export type ShadingMode = 'solid' | 'wireframe' | 'normals' | 'provenance';
export type CameraPreset = 'perspective' | 'orthographic' | 'top' | 'front' | 'side';
export type ActiveTool = 'cursor' | 'rotate' | 'pan' | 'measure' | 'slice' | 'transform' | 'paint' | 'select';
export type TransformMode = 'translate' | 'rotate' | 'scale' | 'none';
export type TransformSpace = 'world' | 'local';
export type SelectionMode = 'object' | 'vertex' | 'face';

interface WorkspaceState {
  activeProject: ProjectSummary | null;
  activeAsset: AssetRecord | null;
  selectedEvidence: EvidenceItem | null;
  
  // 3D Viewport Controls
  shadingMode: ShadingMode;
  cameraPreset: CameraPreset;
  activeTool: ActiveTool;
  showGrid: boolean;
  showAxes: boolean;
  roughness: number;
  metallic: number;
  baseColor: string;
  wireframeColor: string;
  
  // Interactive Transform Gizmos & Snapping
  transformMode: TransformMode;
  transformSpace: TransformSpace;
  snapEnabled: boolean;
  snapTranslation: number;
  snapRotation: number;
  snapScale: number;
  
  // Sub-Mesh Selection & Geometry Tools
  selectionMode: SelectionMode;
  selectedFaces: number[];
  selectedVertices: number[];

  // Texture Paint Brush
  paintBrush: {
    active: boolean;
    color: string;
    size: number;
    opacity: number;
  };

  // Measurement & Comparison
  measurement: {
    active: boolean;
    p1: [number, number, number] | null;
    p2: [number, number, number] | null;
    distanceCm: number | null;
  };
  evidenceComparison: boolean;
  uvDrawerOpen: boolean;

  // Revisions & Diagnostics
  diagnostics: MeshDiagnostics | null;
  revisions: AssetRevision[];
  history: Array<{ description: string; timestamp: string }>;

  // Transforms
  transforms: {
    posX: number;
    posY: number;
    posZ: number;
    rotX: number;
    rotY: number;
    rotZ: number;
    scale: number;
  };

  // Actions
  setActiveProject: (project: ProjectSummary | null) => void;
  setActiveAsset: (asset: AssetRecord | null) => void;
  setSelectedEvidence: (evidence: EvidenceItem | null) => void;
  setShadingMode: (mode: ShadingMode) => void;
  setCameraPreset: (preset: CameraPreset) => void;
  setActiveTool: (tool: ActiveTool) => void;
  toggleGrid: () => void;
  toggleAxes: () => void;
  setMaterialProps: (roughness: number, metallic: number) => void;
  setBaseColor: (color: string) => void;
  updateTransforms: (transforms: Partial<WorkspaceState['transforms']>) => void;
  resetTransforms: () => void;

  setTransformMode: (mode: TransformMode) => void;
  setTransformSpace: (space: TransformSpace) => void;
  toggleSnap: () => void;
  setSnapValues: (translation: number, rotation: number, scale: number) => void;
  setSelectionMode: (mode: SelectionMode) => void;
  setSelectedFaces: (faces: number[]) => void;
  toggleSelectFace: (faceIndex: number) => void;
  clearSelection: () => void;
  
  setPaintBrush: (brush: Partial<WorkspaceState['paintBrush']>) => void;
  setMeasurement: (measurement: Partial<WorkspaceState['measurement']>) => void;
  resetMeasurement: () => void;
  setEvidenceComparison: (enabled: boolean) => void;
  setUvDrawerOpen: (open: boolean) => void;
  setDiagnostics: (diagnostics: MeshDiagnostics | null) => void;
  setRevisions: (revisions: AssetRevision[]) => void;
  pushHistory: (description: string) => void;
}

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
  activeProject: null,
  activeAsset: null,
  selectedEvidence: null,

  shadingMode: 'solid',
  cameraPreset: 'perspective',
  activeTool: 'cursor',
  showGrid: true,
  showAxes: true,
  roughness: 0.5,
  metallic: 0.1,
  baseColor: '#E4E4E7',
  wireframeColor: '#06B6D4',

  transformMode: 'translate',
  transformSpace: 'world',
  snapEnabled: false,
  snapTranslation: 0.1,
  snapRotation: 15,
  snapScale: 0.1,

  selectionMode: 'object',
  selectedFaces: [],
  selectedVertices: [],

  paintBrush: {
    active: false,
    color: '#7C3AED',
    size: 24,
    opacity: 0.9,
  },

  measurement: {
    active: false,
    p1: null,
    p2: null,
    distanceCm: null,
  },
  evidenceComparison: false,
  uvDrawerOpen: false,

  diagnostics: null,
  revisions: [],
  history: [],

  transforms: {
    posX: 0,
    posY: 0,
    posZ: 0,
    rotX: 0,
    rotY: 0,
    rotZ: 0,
    scale: 1,
  },

  setActiveProject: (project) => set({ activeProject: project }),
  setActiveAsset: (asset) => set({ activeAsset: asset }),
  setSelectedEvidence: (evidence) => set({ selectedEvidence: evidence }),
  setShadingMode: (mode) => set({ shadingMode: mode }),
  setCameraPreset: (preset) => set({ cameraPreset: preset }),
  setActiveTool: (tool) => set({ activeTool: tool }),
  toggleGrid: () => set((state) => ({ showGrid: !state.showGrid })),
  toggleAxes: () => set((state) => ({ showAxes: !state.showAxes })),
  setMaterialProps: (roughness, metallic) => set({ roughness, metallic }),
  setBaseColor: (baseColor) => set({ baseColor }),
  updateTransforms: (newTransforms) =>
    set((state) => ({
      transforms: { ...state.transforms, ...newTransforms },
    })),
  resetTransforms: () =>
    set({
      transforms: {
        posX: 0,
        posY: 0,
        posZ: 0,
        rotX: 0,
        rotY: 0,
        rotZ: 0,
        scale: 1,
      },
    }),

  setTransformMode: (transformMode) => set({ transformMode }),
  setTransformSpace: (transformSpace) => set({ transformSpace }),
  toggleSnap: () => set((state) => ({ snapEnabled: !state.snapEnabled })),
  setSnapValues: (translation, rotation, scale) =>
    set({ snapTranslation: translation, snapRotation: rotation, snapScale: scale }),
  setSelectionMode: (selectionMode) => set({ selectionMode }),
  setSelectedFaces: (selectedFaces) => set({ selectedFaces }),
  toggleSelectFace: (faceIndex) =>
    set((state) => {
      const exists = state.selectedFaces.includes(faceIndex);
      return {
        selectedFaces: exists
          ? state.selectedFaces.filter((f) => f !== faceIndex)
          : [...state.selectedFaces, faceIndex],
      };
    }),
  clearSelection: () => set({ selectedFaces: [], selectedVertices: [] }),

  setPaintBrush: (brush) =>
    set((state) => ({ paintBrush: { ...state.paintBrush, ...brush } })),
  setMeasurement: (m) =>
    set((state) => ({ measurement: { ...state.measurement, ...m } })),
  resetMeasurement: () =>
    set({
      measurement: {
        active: false,
        p1: null,
        p2: null,
        distanceCm: null,
      },
    }),
  setEvidenceComparison: (evidenceComparison) => set({ evidenceComparison }),
  setUvDrawerOpen: (uvDrawerOpen) => set({ uvDrawerOpen }),
  setDiagnostics: (diagnostics) => set({ diagnostics }),
  setRevisions: (revisions) => set({ revisions }),
  pushHistory: (description) =>
    set((state) => ({
      history: [
        { description, timestamp: new Date().toLocaleTimeString() },
        ...state.history.slice(0, 49),
      ],
    })),
}));
