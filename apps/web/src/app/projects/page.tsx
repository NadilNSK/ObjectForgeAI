'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  FolderPlus,
  Box,
  Layers,
  FileCode,
  Calendar,
  Trash2,
  ExternalLink,
  Plus,
  ArrowRight,
  Sparkles,
} from 'lucide-react';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { useAuthStore } from '@/stores/authStore';
import { apiClient, ProjectSummary, AssetRecord } from '@/lib/api-client';
import { formatDate, formatBytes } from '@/lib/utils';
import EvidenceWorkspace from '@/components/evidence/EvidenceWorkspace';

export default function ProjectsPage() {
  const { activeProject, setActiveProject, setActiveAsset } = useWorkspaceStore();
  const { isAuthenticated } = useAuthStore();

  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [projectAssets, setProjectAssets] = useState<AssetRecord[]>([]);
  const [activeTab, setActiveTab] = useState<'evidence' | 'assets'>('evidence');
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDesc, setNewProjectDesc] = useState('');
  const [isCreating, setIsCreating] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await apiClient.listProjects();
      setProjects(data);

      const target = activeProject || (data.length > 0 ? data[0] : null);
      if (target) {
        if (!activeProject) setActiveProject(target);
        const assets = await apiClient.listAssets(target.id);
        setProjectAssets(assets);
      }
    } catch (err: any) {
      setError(err.message || 'Please sign in to view your projects.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [activeProject?.id]);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newProjectName.trim()) return;

    setIsCreating(true);
    setError(null);
    try {
      const created = await apiClient.createProject({
        name: newProjectName.trim(),
        description: newProjectDesc.trim() || undefined,
      });
      setNewProjectName('');
      setNewProjectDesc('');
      setActiveProject(created);
      await loadAll();
    } catch (err: any) {
      setError(err.message || 'Failed to create project');
    } finally {
      setIsCreating(false);
    }
  };

  const handleDeleteProject = async (projectId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this project?')) return;
    try {
      await apiClient.deleteProject(projectId);
      if (activeProject?.id === projectId) {
        setActiveProject(null);
      }
      await loadAll();
    } catch (err: any) {
      setError(err.message || 'Failed to delete project');
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 md:p-8 max-w-7xl mx-auto space-y-8 select-none">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-6">
        <div>
          <h1 className="text-2xl font-bold font-display tracking-tight text-white flex items-center gap-2.5">
            <FolderPlus className="w-6 h-6 text-primary-light" />
            <span>Projects & Asset Library</span>
          </h1>
          <p className="text-xs text-foreground-muted mt-1">
            Organize real physical scans, inspect multi-view evidence, and manage exported 3D assets.
          </p>
        </div>

        {/* Project Creator Form */}
        <form onSubmit={handleCreateProject} className="flex items-center gap-2">
          <input
            type="text"
            placeholder="New Project Title..."
            value={newProjectName}
            onChange={(e) => setNewProjectName(e.target.value)}
            className="bg-surface border border-border rounded-xl px-3.5 py-1.5 text-xs text-foreground placeholder-foreground-muted focus:outline-none focus:border-primary transition"
          />
          <button
            type="submit"
            disabled={isCreating}
            className="bg-primary hover:bg-primary-hover text-white text-xs font-semibold px-4 py-2 rounded-xl transition shadow-glow-primary flex items-center space-x-1.5 disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{isCreating ? 'Creating...' : 'New Project'}</span>
          </button>
        </form>
      </div>

      {error && (
        <div className="p-3 text-xs text-rose-300 bg-rose-950/40 border border-rose-800 rounded-xl">
          {error}
        </div>
      )}

      {/* Projects Grid */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold text-foreground uppercase tracking-wider">
          Reconstruction Workspaces ({projects.length})
        </h2>

        {projects.length === 0 && !isLoading && (
          <div className="border border-dashed border-border rounded-2xl p-10 text-center text-foreground-muted text-xs space-y-3">
            <Box className="w-8 h-8 text-foreground-muted mx-auto opacity-50" />
            <p>No projects found. Create a new project above to begin 3D reconstruction.</p>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((proj) => {
            const isSelected = activeProject?.id === proj.id;
            return (
              <div
                key={proj.id}
                onClick={() => setActiveProject(proj)}
                className={`p-5 rounded-2xl border transition cursor-pointer flex flex-col justify-between ${
                  isSelected
                    ? 'bg-surface-elevated border-primary shadow-glow-primary'
                    : 'bg-surface border-border hover:border-border-active hover:bg-surface-elevated/50'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-mono text-secondary px-2 py-0.5 rounded bg-secondary/10 border border-secondary/20">
                      ID: {proj.id.slice(0, 8)}
                    </span>
                    <button
                      onClick={(e) => handleDeleteProject(proj.id, e)}
                      title="Delete Project"
                      className="text-foreground-muted hover:text-rose-400 p-1 rounded transition"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <h3 className="font-bold text-sm text-foreground mb-1">{proj.name}</h3>
                  <p className="text-xs text-foreground-muted line-clamp-2">
                    {proj.description || 'No description provided.'}
                  </p>
                </div>

                <div className="mt-4 pt-3 border-t border-border/80 flex items-center justify-between text-[11px] text-foreground-muted">
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3 h-3" />
                    {formatDate(proj.created_at)}
                  </span>
                  <Link
                    href="/"
                    onClick={() => setActiveProject(proj)}
                    className="text-primary-light hover:text-white flex items-center gap-1 font-semibold"
                  >
                    <span>Open in Studio</span>
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Active Project Workspace Section */}
      {activeProject && (
        <div className="space-y-4 pt-4 border-t border-border">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center space-x-3">
              <button
                type="button"
                onClick={() => setActiveTab('evidence')}
                className={`text-sm font-semibold uppercase tracking-wider py-1 px-3 rounded-xl border transition ${
                  activeTab === 'evidence'
                    ? 'bg-primary/20 text-primary-light border-primary/40'
                    : 'text-foreground-muted hover:text-white border-transparent'
                }`}
              >
                Evidence Workspace
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('assets')}
                className={`text-sm font-semibold uppercase tracking-wider py-1 px-3 rounded-xl border transition ${
                  activeTab === 'assets'
                    ? 'bg-primary/20 text-primary-light border-primary/40'
                    : 'text-foreground-muted hover:text-white border-transparent'
                }`}
              >
                3D Asset Library ({projectAssets.length})
              </button>
            </div>
            <Link
              href="/"
              className="text-xs text-secondary hover:underline flex items-center gap-1 font-medium"
            >
              <span>Back to Studio Viewport</span>
              <ExternalLink className="w-3 h-3" />
            </Link>
          </div>

          {activeTab === 'evidence' ? (
            <div className="h-[75vh] border border-border rounded-2xl overflow-hidden shadow-2xl">
              <EvidenceWorkspace
                projectId={activeProject.id}
                projectName={activeProject.name}
                onLaunchReconstruction={() => {
                  window.location.href = '/';
                }}
              />
            </div>
          ) : projectAssets.length === 0 ? (
            <div className="border border-dashed border-border rounded-2xl p-8 text-center text-foreground-muted text-xs">
              No 3D assets generated yet. Upload evidence in the Studio to reconstruct your first model.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {projectAssets.map((asset) => (
                <div
                  key={asset.id}
                  className="bg-surface border border-border hover:border-primary/50 p-4 rounded-2xl transition space-y-3"
                >
                  <div className="h-32 rounded-xl bg-surface-subdued border border-border flex items-center justify-center relative overflow-hidden group">
                    <Box className="w-10 h-10 text-primary-light group-hover:scale-110 transition duration-300" />
                    <span className="absolute top-2 right-2 text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-surface border border-border text-foreground">
                      {asset.file_type}
                    </span>
                  </div>

                  <div>
                    <h4 className="font-semibold text-xs text-foreground truncate">{asset.name}</h4>
                    <div className="flex items-center justify-between text-[11px] text-foreground-muted mt-1 font-mono">
                      <span>{asset.polygon_count.toLocaleString()} Polys</span>
                      <span>{formatBytes(asset.file_size)}</span>
                    </div>
                  </div>

                  <div className="pt-2 border-t border-border flex gap-2">
                    <Link
                      href="/"
                      onClick={() => setActiveAsset(asset)}
                      className="flex-1 py-1.5 text-center text-xs font-semibold bg-primary/20 hover:bg-primary text-white rounded-lg transition"
                    >
                      View in 3D
                    </Link>
                    <a
                      href={apiClient.getAssetDownloadUrl(activeProject.id, asset.id)}
                      download
                      className="px-3 py-1.5 text-center text-xs font-semibold bg-surface-elevated hover:bg-surface border border-border rounded-lg text-foreground transition"
                    >
                      Download
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
