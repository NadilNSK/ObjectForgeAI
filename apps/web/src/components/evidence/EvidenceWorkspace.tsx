'use client';

import React, { useState, useEffect, useMemo, useRef } from 'react';
import {
  UploadCloud,
  Camera,
  Layers,
  Sparkles,
  AlertTriangle,
  CheckCircle2,
  Trash2,
  RefreshCw,
  Search,
  Filter,
  ArrowUpDown,
  Grid,
  List as ListIcon,
  Eye,
  FileImage,
  Video,
  ShieldCheck,
  CheckSquare,
  Square,
  SlidersHorizontal,
  ChevronDown,
  Info,
  ExternalLink,
} from 'lucide-react';
import {
  apiClient,
  EvidenceItem,
  CrossEvidenceAnalysis,
} from '@/lib/api-client';
import { formatBytes, formatDate } from '@/lib/utils';
import EvidenceInspectionModal from './EvidenceInspectionModal';
import LiveCameraCaptureModal from '@/components/camera/LiveCameraCaptureModal';

interface EvidenceWorkspaceProps {
  projectId: string;
  projectName?: string;
  onLaunchReconstruction?: (selectedEvidenceIds?: string[]) => void;
}

export default function EvidenceWorkspace({
  projectId,
  projectName = 'Object Reconstruction Project',
  onLaunchReconstruction,
}: EvidenceWorkspaceProps) {
  const [evidenceList, setEvidenceList] = useState<EvidenceItem[]>([]);
  const [consistencyData, setConsistencyData] = useState<CrossEvidenceAnalysis | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<{ total: number; done: number }>({ total: 0, done: 0 });
  const [error, setError] = useState<string | null>(null);

  // Selection
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  // Filtering & Sorting
  const [searchQuery, setSearchQuery] = useState('');
  const [modalityFilter, setModalityFilter] = useState<'all' | 'image' | 'video' | 'live'>('all');
  const [qualityFilter, setQualityFilter] = useState<'all' | 'sharp' | 'retake' | 'duplicate'>('all');
  const [sortBy, setSortBy] = useState<'newest' | 'oldest' | 'sharpness' | 'size' | 'name'>('newest');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');

  // Modals
  const [inspectedItem, setInspectedItem] = useState<EvidenceItem | null>(null);
  const [isLiveCameraOpen, setIsLiveCameraOpen] = useState(false);
  const [showRecommendations, setShowRecommendations] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  // Load evidence and cross-evidence analysis
  const loadData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const items = await apiClient.listEvidence(projectId);
      setEvidenceList(items);

      if (items.length > 0) {
        apiClient
          .getEvidenceConsistency(projectId)
          .then(setConsistencyData)
          .catch(() => {});
      } else {
        setConsistencyData(null);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load project evidence.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [projectId]);

  // Batch Upload Handler
  const handleBatchUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const files = Array.from(e.target.files);
    setIsUploading(true);
    setError(null);
    setUploadProgress({ total: files.length, done: 0 });

    try {
      // Chunk uploads in groups of 4 for responsive UX
      const chunkSize = 4;
      for (let i = 0; i < files.length; i += chunkSize) {
        const chunk = files.slice(i, i + chunkSize);
        await apiClient.uploadEvidenceBatch(projectId, chunk);
        setUploadProgress((p) => ({ ...p, done: Math.min(files.length, i + chunk.length) }));
      }
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Upload failed. Please check network connection and file formats.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  // Drag & Drop
  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    if (!e.dataTransfer.files || e.dataTransfer.files.length === 0) return;
    const files = Array.from(e.dataTransfer.files);
    setIsUploading(true);
    setError(null);
    setUploadProgress({ total: files.length, done: 0 });

    try {
      await apiClient.uploadEvidenceBatch(projectId, files);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  };

  // Single Item Delete
  const handleDeleteItem = async (evidenceId: string, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    if (!confirm('Permanently remove this evidence file from MinIO and PostgreSQL?')) return;
    try {
      await apiClient.deleteEvidence(projectId, evidenceId);
      setSelectedIds((prev) => {
        const next = new Set(prev);
        next.delete(evidenceId);
        return next;
      });
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to delete evidence file');
    }
  };

  // Batch Delete
  const handleBatchDelete = async () => {
    if (selectedIds.size === 0) return;
    if (!confirm(`Delete ${selectedIds.size} selected evidence file(s)?`)) return;

    try {
      await apiClient.deleteEvidenceBatch(projectId, Array.from(selectedIds));
      setSelectedIds(new Set());
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to delete selected evidence files');
    }
  };

  // Selection toggles
  const handleToggleSelect = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleSelectAll = () => {
    if (selectedIds.size === filteredItems.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(filteredItems.map((item) => item.id)));
    }
  };

  // Duplicate Pruning Action
  const handlePruneDuplicates = async () => {
    if (!consistencyData || consistencyData.duplicates.length === 0) return;
    // Collect the redundant IDs from each duplicate pair
    const redundantIds = Array.from(new Set(consistencyData.duplicates.map((d) => d.evidence_id_2)));
    if (!confirm(`Prune ${redundantIds.length} redundant duplicate/near-identical shot(s)?`)) return;

    try {
      await apiClient.deleteEvidenceBatch(projectId, redundantIds);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to prune duplicates');
    }
  };

  // Set of duplicate IDs for quick lookup
  const duplicateIdSet = useMemo(() => {
    if (!consistencyData) return new Set<string>();
    const ids = new Set<string>();
    consistencyData.duplicates.forEach((d) => {
      ids.add(d.evidence_id_1);
      ids.add(d.evidence_id_2);
    });
    return ids;
  }, [consistencyData]);

  // Filter & Sort Logic
  const filteredItems = useMemo(() => {
    return evidenceList
      .filter((item) => {
        const name = (item.filename || item.file_name || '').toLowerCase();
        if (searchQuery && !name.includes(searchQuery.toLowerCase())) return false;

        // Modality
        if (modalityFilter === 'image' && item.file_type === 'video') return false;
        if (modalityFilter === 'video' && item.file_type !== 'video') return false;
        if (modalityFilter === 'live') {
          const source = item.metadata_json?.source;
          if (source !== 'live_camera_capture') return false;
        }

        // Quality
        const quality = item.metadata_json?.quality;
        if (qualityFilter === 'retake' && !quality?.needs_retake) return false;
        if (qualityFilter === 'sharp' && quality?.needs_retake) return false;
        if (qualityFilter === 'duplicate' && !duplicateIdSet.has(item.id)) return false;

        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'newest') {
          return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
        }
        if (sortBy === 'oldest') {
          return new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
        }
        if (sortBy === 'size') {
          const sizeA = a.file_size_bytes || a.file_size || 0;
          const sizeB = b.file_size_bytes || b.file_size || 0;
          return sizeB - sizeA;
        }
        if (sortBy === 'sharpness') {
          const sA = a.metadata_json?.quality?.sharpness_laplacian_var || 0;
          const sB = b.metadata_json?.quality?.sharpness_laplacian_var || 0;
          return sB - sA;
        }
        if (sortBy === 'name') {
          const nA = a.filename || a.file_name || '';
          const nB = b.filename || b.file_name || '';
          return nA.localeCompare(nB);
        }
        return 0;
      });
  }, [evidenceList, searchQuery, modalityFilter, qualityFilter, sortBy, duplicateIdSet]);

  return (
    <div data-testid="evidence-workspace" className="flex-1 flex flex-col h-full bg-background overflow-hidden select-none">
      {/* 1. TOP HEADER & CONSISTENCY READINESS BAR */}
      <div className="border-b border-border bg-surface px-6 py-4 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <div className="flex items-center space-x-2">
              <h1 className="text-xl font-bold font-display text-white tracking-tight">
                Evidence Management Workspace
              </h1>
              <span className="text-xs px-2.5 py-0.5 rounded-full bg-primary/20 text-primary-light font-mono border border-primary/30">
                {evidenceList.length} Files Cataloged
              </span>
            </div>
            <p className="text-xs text-foreground-muted mt-0.5">
              Project: <span className="text-white font-medium">{projectName}</span> • Physical photogrammetry pre-flight verification
            </p>
          </div>

          <div className="flex items-center space-x-2.5">
            {/* Live Camera Launch */}
            <button
              type="button"
              onClick={() => setIsLiveCameraOpen(true)}
              className="px-3.5 py-2 rounded-xl bg-gradient-to-r from-secondary/20 to-primary/20 hover:from-secondary/30 hover:to-primary/30 text-white border border-secondary/40 font-semibold text-xs flex items-center space-x-2 shadow-sm transition"
            >
              <Camera className="w-4 h-4 text-secondary" />
              <span>Capture Live</span>
            </button>

            {/* Upload Batch Button */}
            <label className="px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover text-white font-semibold text-xs flex items-center space-x-2 shadow-glow-primary cursor-pointer transition">
              <UploadCloud className="w-4 h-4" />
              <span>Upload Batch</span>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="image/*,video/*"
                onChange={handleBatchUpload}
                disabled={isUploading}
                className="hidden"
              />
            </label>

            {/* Launch 3D Reconstruction */}
            {onLaunchReconstruction && (
              <button
                type="button"
                onClick={() => onLaunchReconstruction(selectedIds.size > 0 ? Array.from(selectedIds) : undefined)}
                disabled={evidenceList.length === 0}
                className="px-4 py-2 rounded-xl bg-secondary hover:bg-secondary-hover text-black font-semibold text-xs flex items-center space-x-2 shadow transition disabled:opacity-40"
              >
                <Sparkles className="w-4 h-4" />
                <span>
                  {selectedIds.size > 0 ? `Reconstruct Selected (${selectedIds.size})` : 'Reconstruct Object'}
                </span>
              </button>
            )}
          </div>
        </div>

        {/* Reconstruction Readiness & Consistency Bar */}
        {consistencyData && (
          <div className="p-3 bg-surface-subdued border border-border rounded-xl space-y-2.5">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 text-xs">
              <div className="flex items-center space-x-4">
                <div className="flex items-center space-x-2">
                  <span className="text-foreground-muted">Reconstruction Readiness:</span>
                  <span
                    className={`font-mono font-bold px-2 py-0.5 rounded ${
                      consistencyData.readiness_score >= 80
                        ? 'bg-secondary/20 text-secondary border border-secondary/30'
                        : consistencyData.readiness_score >= 50
                        ? 'bg-amber-400/20 text-amber-300 border border-amber-400/30'
                        : 'bg-red-500/20 text-red-300 border border-red-500/30'
                    }`}
                  >
                    {consistencyData.readiness_score}% ({consistencyData.readiness_status.replace(/_/g, ' ')})
                  </span>
                </div>

                <div className="hidden sm:flex items-center space-x-1.5 text-foreground-muted">
                  <span>Sequential Overlap:</span>
                  <span className="font-mono text-white font-semibold">
                    {consistencyData.overlap_analysis.mean_adjacent_overlap_pct}%
                  </span>
                  {consistencyData.overlap_analysis.meets_60_pct_rule ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-secondary" />
                  ) : (
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                  )}
                </div>

                <div className="hidden md:flex items-center space-x-1.5 text-foreground-muted">
                  <span>Target Class:</span>
                  <span className="font-mono text-primary-light font-semibold">
                    {consistencyData.target_consistency.dominant_category} (
                    {consistencyData.target_consistency.consistency_pct}%)
                  </span>
                </div>
              </div>

              <div className="flex items-center space-x-2">
                {consistencyData.duplicates.length > 0 && (
                  <button
                    type="button"
                    onClick={handlePruneDuplicates}
                    className="text-[11px] font-semibold text-amber-300 bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 px-2 py-1 rounded-lg flex items-center space-x-1 transition"
                  >
                    <AlertTriangle className="w-3 h-3" />
                    <span>Prune {consistencyData.duplicates.length} Duplicates</span>
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setShowRecommendations(!showRecommendations)}
                  className="text-[11px] text-foreground-muted hover:text-white flex items-center space-x-1"
                >
                  <span>{showRecommendations ? 'Hide Tips' : 'Readiness Tips'}</span>
                  <ChevronDown
                    className={`w-3.5 h-3.5 transition-transform ${showRecommendations ? 'rotate-180' : ''}`}
                  />
                </button>
              </div>
            </div>

            {/* Recommendations expander */}
            {showRecommendations && (
              <div className="pt-2 border-t border-border/60 text-xs text-foreground-muted space-y-1">
                {consistencyData.recommendations.map((rec, idx) => (
                  <p key={idx} className="flex items-start space-x-1.5">
                    <span className="text-secondary">•</span>
                    <span>{rec}</span>
                  </p>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Upload Progress Bar */}
        {isUploading && (
          <div className="p-3 bg-secondary/10 border border-secondary/30 rounded-xl flex items-center justify-between text-xs text-secondary">
            <div className="flex items-center space-x-2">
              <RefreshCw className="w-4 h-4 animate-spin" />
              <span>
                Ingesting evidence batch to MinIO S3... ({uploadProgress.done} of {uploadProgress.total} files complete)
              </span>
            </div>
            <span className="font-mono font-bold">
              {Math.round((uploadProgress.done / Math.max(1, uploadProgress.total)) * 100)}%
            </span>
          </div>
        )}
      </div>

      {/* 2. TOOLBAR: SEARCH, FILTERS, SELECTION & VIEW TOGGLE */}
      <div className="px-6 py-3 border-b border-border bg-surface-subdued flex flex-wrap items-center justify-between gap-3 text-xs">
        {/* Left: Search & Filter Tabs */}
        <div className="flex items-center space-x-2 flex-wrap">
          {/* Search Box */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-foreground-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search filename..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-8 pr-3 py-1.5 bg-surface border border-border rounded-lg text-white text-xs focus:outline-none focus:border-primary w-40 sm:w-48"
            />
          </div>

          {/* Modality Filter */}
          <div className="flex items-center bg-surface border border-border rounded-lg p-0.5">
            <button
              onClick={() => setModalityFilter('all')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                modalityFilter === 'all' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
              }`}
            >
              All
            </button>
            <button
              onClick={() => setModalityFilter('image')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                modalityFilter === 'image' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Photos
            </button>
            <button
              onClick={() => setModalityFilter('video')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                modalityFilter === 'video' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Videos
            </button>
            <button
              onClick={() => setModalityFilter('live')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                modalityFilter === 'live' ? 'bg-primary text-white' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Live Keys
            </button>
          </div>

          {/* Quality Filter */}
          <div className="flex items-center bg-surface border border-border rounded-lg p-0.5">
            <button
              onClick={() => setQualityFilter('all')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                qualityFilter === 'all' ? 'bg-secondary text-black' : 'text-foreground-muted hover:text-white'
              }`}
            >
              All Quality
            </button>
            <button
              onClick={() => setQualityFilter('sharp')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                qualityFilter === 'sharp' ? 'bg-secondary text-black' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Sharp
            </button>
            <button
              onClick={() => setQualityFilter('retake')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                qualityFilter === 'retake' ? 'bg-amber-400 text-black' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Retake Flag
            </button>
            <button
              onClick={() => setQualityFilter('duplicate')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                qualityFilter === 'duplicate' ? 'bg-amber-400 text-black' : 'text-foreground-muted hover:text-white'
              }`}
            >
              Duplicates
            </button>
          </div>
        </div>

        {/* Right: Sorting, Selection Actions & View Toggle */}
        <div className="flex items-center space-x-2.5">
          {/* Multi-selection info & batch delete */}
          {selectedIds.size > 0 && (
            <div className="flex items-center space-x-2 bg-primary/10 border border-primary/30 px-2.5 py-1 rounded-lg">
              <span className="font-mono text-primary-light font-bold">
                {selectedIds.size} selected
              </span>
              <button
                type="button"
                onClick={handleBatchDelete}
                className="text-red-400 hover:text-red-300 font-semibold flex items-center space-x-1"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete</span>
              </button>
            </div>
          )}

          {/* Select All Toggle */}
          <button
            type="button"
            onClick={handleSelectAll}
            className="p-1.5 rounded-lg border border-border bg-surface text-foreground-muted hover:text-white transition flex items-center space-x-1"
            title="Toggle Select All"
          >
            {selectedIds.size === filteredItems.length && filteredItems.length > 0 ? (
              <CheckSquare className="w-4 h-4 text-primary-light" />
            ) : (
              <Square className="w-4 h-4" />
            )}
            <span className="hidden sm:inline">Select All</span>
          </button>

          {/* Sort Selector */}
          <div className="flex items-center space-x-1 bg-surface border border-border rounded-lg px-2 py-1">
            <ArrowUpDown className="w-3.5 h-3.5 text-foreground-muted" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as any)}
              className="bg-transparent text-foreground text-xs focus:outline-none font-mono"
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="sharpness">Highest Sharpness</option>
              <option value="size">Largest Size</option>
              <option value="name">Filename A-Z</option>
            </select>
          </div>

          {/* View Mode Toggle */}
          <div className="flex items-center bg-surface border border-border rounded-lg p-0.5">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-1 rounded ${viewMode === 'grid' ? 'bg-surface-elevated text-white' : 'text-foreground-muted'}`}
            >
              <Grid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`p-1 rounded ${viewMode === 'list' ? 'bg-surface-elevated text-white' : 'text-foreground-muted'}`}
            >
              <ListIcon className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* 3. MAIN GALLERY VIEWPORT */}
      <div
        className="flex-1 overflow-y-auto p-6"
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
      >
        {isLoading ? (
          <div className="flex flex-col items-center justify-center h-64 text-foreground-muted space-y-3">
            <RefreshCw className="w-6 h-6 animate-spin text-primary-light" />
            <span className="text-sm">Cataloging evidence and computing photometrics...</span>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-72 border-2 border-dashed border-border rounded-2xl p-8 text-center space-y-3">
            <UploadCloud className="w-10 h-10 text-foreground-muted mx-auto" />
            <h3 className="text-base font-bold text-white">No Evidence Files Found</h3>
            <p className="text-xs text-foreground-muted max-w-md">
              Drag and drop multi-view photographs or turntable videos here, or use the Live Camera capture to record orbit keyframes.
            </p>
            <div className="flex items-center space-x-3 pt-2">
              <button
                type="button"
                onClick={() => setIsLiveCameraOpen(true)}
                className="px-4 py-2 rounded-xl bg-secondary text-black font-semibold text-xs flex items-center space-x-1.5"
              >
                <Camera className="w-4 h-4" />
                <span>Launch Camera</span>
              </button>
              <label className="px-4 py-2 rounded-xl bg-primary text-white font-semibold text-xs cursor-pointer flex items-center space-x-1.5">
                <UploadCloud className="w-4 h-4" />
                <span>Browse Files</span>
                <input
                  type="file"
                  multiple
                  accept="image/*,video/*"
                  onChange={handleBatchUpload}
                  className="hidden"
                />
              </label>
            </div>
          </div>
        ) : viewMode === 'grid' ? (
          /* GRID VIEW */
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
            {filteredItems.map((item) => {
              const quality = item.metadata_json?.quality;
              const isSelected = selectedIds.has(item.id);
              const isDuplicate = duplicateIdSet.has(item.id);
              const isVideo = item.file_type === 'video' || (item.filename || '').endsWith('.mp4');
              const downloadUrl =
                item.download_url ||
                apiClient.getApiBaseUrl() + `/api/v1/storage/download/objectforge-evidence/${item.storage_path}`;

              return (
                <div
                  key={item.id}
                  onClick={() => setInspectedItem(item)}
                  className={`group relative bg-surface border rounded-xl overflow-hidden shadow transition hover:border-primary/60 cursor-pointer flex flex-col ${
                    isSelected ? 'border-primary ring-2 ring-primary/40' : 'border-border'
                  }`}
                >
                  {/* Thumbnail Container */}
                  <div className="relative aspect-square bg-black/90 flex items-center justify-center overflow-hidden">
                    {isVideo ? (
                      <div className="flex flex-col items-center justify-center text-foreground-muted">
                        <Video className="w-10 h-10 text-secondary mb-1" />
                        <span className="text-[10px] font-mono">VIDEO</span>
                      </div>
                    ) : (
                      <img
                        src={downloadUrl}
                        alt={item.filename || 'Evidence Thumbnail'}
                        className="w-full h-full object-cover group-hover:scale-105 transition duration-200"
                        loading="lazy"
                      />
                    )}

                    {/* Top Select Checkbox */}
                    <div
                      onClick={(e) => handleToggleSelect(item.id, e)}
                      className="absolute top-2 left-2 z-10 p-1 rounded bg-black/60 hover:bg-black/90 transition text-white"
                    >
                      {isSelected ? (
                        <CheckSquare className="w-4 h-4 text-primary-light" />
                      ) : (
                        <Square className="w-4 h-4 text-foreground-muted" />
                      )}
                    </div>

                    {/* Quality Badges */}
                    <div className="absolute top-2 right-2 z-10 flex flex-col gap-1 items-end">
                      {quality?.needs_retake && (
                        <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-amber-500/90 text-black shadow">
                          RETAKE
                        </span>
                      )}
                      {isDuplicate && (
                        <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-red-500/90 text-white shadow">
                          DUP
                        </span>
                      )}
                      {quality?.sharpness_laplacian_var !== undefined && (
                        <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-black/70 text-secondary border border-secondary/30 backdrop-blur-sm">
                          {Math.round(quality.sharpness_laplacian_var)} σ²
                        </span>
                      )}
                    </div>

                    {/* Hover Overlay Buttons */}
                    <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition flex items-center justify-center space-x-2">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setInspectedItem(item);
                        }}
                        className="p-2 rounded-lg bg-surface text-white hover:bg-primary transition shadow"
                        title="Inspect Deep Zoom & Metadata"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => handleDeleteItem(item.id, e)}
                        className="p-2 rounded-lg bg-surface text-white hover:bg-red-500 transition shadow"
                        title="Delete File"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {/* Info Footer */}
                  <div className="p-2.5 bg-surface-subdued border-t border-border flex flex-col justify-between flex-1">
                    <p className="text-xs font-semibold text-white truncate" title={item.filename || item.file_name}>
                      {item.filename || item.file_name}
                    </p>
                    <div className="flex items-center justify-between text-[10px] text-foreground-muted font-mono mt-1">
                      <span>{formatBytes(item.file_size_bytes || item.file_size || 0)}</span>
                      <span>{item.file_type.toUpperCase()}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          /* LIST VIEW */
          <div className="border border-border rounded-xl bg-surface overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-subdued border-b border-border text-foreground-muted font-semibold uppercase text-[10px]">
                <tr>
                  <th className="p-3 w-10 text-center">
                    <button type="button" onClick={handleSelectAll}>
                      {selectedIds.size === filteredItems.length && filteredItems.length > 0 ? (
                        <CheckSquare className="w-4 h-4 text-primary-light" />
                      ) : (
                        <Square className="w-4 h-4" />
                      )}
                    </button>
                  </th>
                  <th className="p-3">File Name</th>
                  <th className="p-3">Type</th>
                  <th className="p-3">Size</th>
                  <th className="p-3">Sharpness</th>
                  <th className="p-3">Quality Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filteredItems.map((item) => {
                  const quality = item.metadata_json?.quality;
                  const isSelected = selectedIds.has(item.id);

                  return (
                    <tr
                      key={item.id}
                      onClick={() => setInspectedItem(item)}
                      className={`hover:bg-surface-elevated cursor-pointer transition ${
                        isSelected ? 'bg-primary/10' : ''
                      }`}
                    >
                      <td className="p-3 text-center" onClick={(e) => handleToggleSelect(item.id, e)}>
                        {isSelected ? (
                          <CheckSquare className="w-4 h-4 text-primary-light inline" />
                        ) : (
                          <Square className="w-4 h-4 text-foreground-muted inline" />
                        )}
                      </td>
                      <td className="p-3 font-semibold text-white truncate max-w-xs">
                        {item.filename || item.file_name}
                      </td>
                      <td className="p-3 uppercase font-mono text-foreground-muted">{item.file_type}</td>
                      <td className="p-3 font-mono text-foreground-muted">
                        {formatBytes(item.file_size_bytes || item.file_size || 0)}
                      </td>
                      <td className="p-3 font-mono text-secondary">
                        {quality?.sharpness_laplacian_var !== undefined
                          ? `${quality.sharpness_laplacian_var.toFixed(1)} σ²`
                          : 'N/A'}
                      </td>
                      <td className="p-3">
                        {quality?.needs_retake ? (
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                            Retake
                          </span>
                        ) : (
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-secondary/15 text-secondary border border-secondary/30">
                            Pass
                          </span>
                        )}
                      </td>
                      <td className="p-3 text-right space-x-2" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => setInspectedItem(item)}
                          className="p-1 rounded text-foreground-muted hover:text-white"
                          title="Inspect Item"
                        >
                          <Eye className="w-4 h-4 inline" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteItem(item.id)}
                          className="p-1 rounded text-foreground-muted hover:text-red-400"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4 inline" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 4. MODALS & DRAWERS */}
      <EvidenceInspectionModal
        projectId={projectId}
        evidenceItem={inspectedItem}
        isOpen={!!inspectedItem}
        onClose={() => setInspectedItem(null)}
        onItemUpdated={() => loadData()}
        onRetakeRequested={(item) => {
          setIsLiveCameraOpen(true);
        }}
      />

      <LiveCameraCaptureModal
        projectId={projectId}
        isOpen={isLiveCameraOpen}
        onClose={() => setIsLiveCameraOpen(false)}
        onEvidenceSubmitted={() => loadData()}
      />
    </div>
  );
}
