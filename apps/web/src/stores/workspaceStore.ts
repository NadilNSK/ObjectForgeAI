import { create } from 'zustand';
import { ProjectSummary, AssetRecord, EvidenceItem } from '@/lib/api-client';

export type ShadingMode = 'solid' | 'wireframe' | 'normals' | 'provenance';
export type CameraPreset = 'perspective' | 'orthographic' | 'top' | 'front' | 'side';
export type ActiveTool = 'cursor' | 'rotate' | 'pan' | 'measure' | 'slice';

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
  
  // Transform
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
  updateTransforms: (transforms: Partial<WorkspaceState['transforms']>) => void;
  resetTransforms: () => void;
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
}));
