'use client';

import React, { useEffect } from 'react';
import ThreeViewport from '@/components/viewport/ThreeViewport';
import LeftPanel from '@/components/studio/LeftPanel';
import RightInspector from '@/components/studio/RightInspector';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { useAuthStore } from '@/stores/authStore';
import { apiClient } from '@/lib/api-client';

export default function StudioPage() {
  const { activeProject, activeAsset, setActiveProject, setActiveAsset } = useWorkspaceStore();
  const { checkAuth } = useAuthStore();

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  // If project is selected, load its assets to populate the viewport if none selected
  useEffect(() => {
    if (activeProject && !activeAsset) {
      apiClient
        .listAssets(activeProject.id)
        .then((assets) => {
          if (assets && assets.length > 0) {
            setActiveAsset(assets[0]);
          }
        })
        .catch(() => {});
    }
  }, [activeProject, activeAsset, setActiveAsset]);

  const modelDownloadUrl =
    activeProject && activeAsset
      ? apiClient.getAssetDownloadUrl(activeProject.id, activeAsset.id)
      : null;

  return (
    <div className="flex-1 flex h-[calc(100vh-3.5rem)] overflow-hidden bg-background">
      {/* Left Generation & Evidence Panel */}
      <LeftPanel />

      {/* Center 3D Interactive Viewport */}
      <main className="flex-1 flex flex-col p-3 overflow-hidden">
        <ThreeViewport
          modelUrl={modelDownloadUrl}
          modelName={activeAsset ? activeAsset.name : 'Calibration Target (No Model Selected)'}
          polygonCount={activeAsset?.polygon_count ?? 8420}
          vertexCount={activeAsset?.vertex_count ?? 4212}
          observedPercent={activeAsset?.provenance_summary?.percentage_evidence_observed ?? 91.2}
          estimatedPercent={activeAsset?.provenance_summary?.percentage_ai_estimated ?? 8.8}
          className="h-full flex-1"
        />
      </main>

      {/* Right Inspector & Transform Panel */}
      <RightInspector />
    </div>
  );
}
