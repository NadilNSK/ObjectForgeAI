/**
 * src/lib/api-client.ts
 * Comprehensive typed API client communicating with ObjectForge AI FastAPI backend.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface UserProfile {
  id: string;
  email: string;
  full_name?: string;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  description?: string;
  created_at: string;
  updated_at: string;
  user_id: string;
}

export interface EvidenceItem {
  id: string;
  project_id: string;
  filename?: string;
  file_name?: string;
  file_type: string;
  file_size?: number;
  file_size_bytes?: number;
  storage_path: string;
  camera_metadata?: Record<string, any>;
  metadata_json?: Record<string, any>;
  quality_score?: number;
  blur_metric?: number;
  exposure_metric?: number;
  is_valid_evidence?: boolean;
  rejection_reason?: string;
  download_url?: string;
  checksum_sha256?: string;
  checksum?: string;
  created_at: string;
}

export interface EvidenceMetadataFull {
  evidence_id: string;
  project_id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  checksum_sha256: string;
  download_url?: string;
  metadata: Record<string, any>;
  exif?: Record<string, any>;
  camera_intrinsics?: {
    fx_px: number;
    fy_px: number;
    cx_px: number;
    cy_px: number;
    fov_degrees: number;
    source: string;
    model: string;
  };
  quality?: {
    sharpness_laplacian_var: number;
    mean_brightness: number;
    shadow_clipping_ratio: number;
    highlight_clipping_ratio: number;
    needs_retake: boolean;
    retake_reasons: string[];
    perceptual_hash_dhash: string;
  };
  user_target?: {
    label: string;
    category?: string;
    bbox: number[];
    notes?: string;
    is_confirmed: boolean;
  };
}

export interface CrossEvidenceAnalysis {
  total_items: number;
  readiness_score: number;
  readiness_status: string;
  duplicates: Array<{
    evidence_id_1: string;
    evidence_id_2: string;
    hamming_distance: number;
    similarity_pct: number;
  }>;
  target_consistency: {
    is_consistent: boolean;
    dominant_category: string;
    consistency_pct: number;
  };
  overlap_analysis: {
    mean_adjacent_overlap_pct: number;
    meets_60_pct_rule: boolean;
  };
  grouping: {
    photos: number;
    videos: number;
    live_keyframes: number;
  };
  recommendations: string[];
}

export interface MaskEditResult {
  evidence_id: string;
  mask_storage_path: string;
  mask_download_url: string;
  action_applied: string;
  message: string;
}

export interface EvidenceQualityItem {
  evidence_id: string;
  filename: string;
  resolution: number[];
  sharpness_score: number;
  exposure_score: number;
  is_usable: boolean;
  rejection_reasons: string[];
}

export interface EvidenceAnalysisFullResponse {
  project_id: string;
  total_files: number;
  usable_files: number;
  overall_readiness: 'READY' | 'MARGINAL' | 'UNREADY';
  overall_readiness_score: number;
  average_sharpness: number;
  average_exposure: number;
  lighting_consistency_score: number;
  duplicate_groups_count: number;
  capture_guidance: string[];
  items: EvidenceQualityItem[];
  coverage_percent: number;
  overlap_score: number;
  missing_views: string[];
  difficult_material_warnings: string[];
  scale_calibration_guidance: string[];
}

export interface CoverageSector {
  name: string;
  angle_min_deg: number;
  angle_max_deg: number;
  count: number;
  status: 'ADEQUATE' | 'SPARSE' | 'MISSING';
}

export interface CoverageReportResponse {
  project_id: string;
  total_files: number;
  usable_files: number;
  coverage_percent: number;
  elevation_rings: Record<string, { count: number; status: string }>;
  azimuth_sectors: CoverageSector[];
  detected_gaps: string[];
  recommended_next_views: string[];
}

export interface CaptureGuidanceResponse {
  profile: 'quick' | 'accurate' | 'professional';
  profile_label: string;
  target_object_label: string;
  detected_category: string;
  min_photos: number;
  max_photos: number;
  elevation_rings: number;
  material_advice: string[];
  lighting_instructions: string[];
  scale_calibration_instructions: string[];
  difficult_material_warnings: string[];
  sequential_steps: string[];
}

export interface ObjectRecognitionResponse {
  evidence_id: string;
  detections: Array<{
    label: string;
    confidence: number;
    bbox: number[];
    attributes?: Record<string, any>;
  }>;
  primary_target?: {
    label: string;
    confidence: number;
    bbox: number[];
    attributes?: Record<string, any>;
  };
  components: Array<{
    name: string;
    confidence: number;
    bbox: number[];
  }>;
  dominant_colors: string[];
  estimated_materials: Record<string, number>;
}

export interface ReconstructionJob {
  id: string;
  project_id: string;
  engine_mode: 'single_image' | 'photogrammetry' | 'video' | 'hybrid' | 'optimize';
  mode?: string;
  quality_profile: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED' | 'pending' | 'processing' | 'completed' | 'failed' | 'cancelled';
  current_stage?: string;
  display_stage?: string;
  stage_index?: number;
  total_stages?: number;
  progress_percent: number;
  progress_pct?: number;
  stage_message?: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  created_at: string;
  updated_at?: string;
  evidence_count?: number;
  config_json?: Record<string, any>;
  telemetry_json?: Record<string, any>;
}

export interface AssetRecord {
  id: string;
  project_id: string;
  reconstruction_job_id?: string;
  name: string;
  file_type: 'glb' | 'gltf' | 'obj' | 'ply' | 'blend' | 'usdz';
  polygon_count: number;
  vertex_count: number;
  file_size: number;
  storage_path: string;
  created_at: string;
  provenance_summary?: {
    percentage_evidence_observed: number;
    percentage_ai_estimated: number;
    percentage_manually_edited?: number;
    provenance_hash?: string;
    engine_used?: string;
  };
}

export interface AssetProvenance {
  asset_id: string;
  observed_ratio: number;
  ai_estimated_ratio: number;
  manually_edited_ratio: number;
  percentage_evidence_observed: number;
  percentage_ai_estimated: number;
  percentage_manually_edited: number;
  provenance_metadata_json?: Record<string, any>;
}

export interface MeshDiagnostics {
  asset_id: string;
  is_watertight: boolean;
  is_winding_consistent: boolean;
  non_manifold_edges_count: number;
  degenerate_faces_count: number;
  isolated_vertices_count: number;
  euler_characteristic: number;
  surface_area_cm2: number;
  volume_cm3: number;
  bounding_box_dimensions_cm: {
    width: number;
    height: number;
    depth: number;
  };
}

export interface AssetRevision {
  revision_id: string;
  asset_id: string;
  revision_number: number;
  name: string;
  transforms: Record<string, number>;
  material_overrides: Record<string, any>;
  vertex_count: number;
  face_count: number;
  manually_edited_ratio: number;
  created_at: string;
}

export interface HealthTelemetry {
  status: string;
  version: string;
  services: {
    postgres: boolean;
    redis: boolean;
    minio: boolean;
  };
  system: {
    cuda_available: boolean;
    device_name: string;
    vram_total_gb?: number;
    cpu_cores: number;
    ram_total_gb: number;
  };
}

class ApiClient {
  private token: string | null = null;

  constructor() {
    if (typeof window !== 'undefined') {
      this.token = localStorage.getItem('objectforge_token');
    }
  }

  setToken(token: string | null) {
    this.token = token;
    if (typeof window !== 'undefined') {
      if (token) {
        localStorage.setItem('objectforge_token', token);
      } else {
        localStorage.removeItem('objectforge_token');
      }
    }
  }

  getToken(): string | null {
    if (!this.token && typeof window !== 'undefined') {
      this.token = localStorage.getItem('objectforge_token');
    }
    return this.token;
  }

  getApiBaseUrl(): string {
    return API_BASE;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };

    if (!(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(url, { ...options, headers });

    if (!response.ok) {
      let errorMessage = `HTTP Error ${response.status}`;
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorData.message || errorMessage;
      } catch {
        // use fallback message
      }
      throw new Error(errorMessage);
    }

    if (response.status === 204) {
      return {} as T;
    }

    return response.json();
  }

  // --- Health Telemetry ---
  async getHealth(): Promise<HealthTelemetry> {
    return this.request<HealthTelemetry>('/api/health');
  }

  // --- Authentication ---
  async register(data: { email: string; password: string; full_name?: string }): Promise<UserProfile> {
    return this.request<UserProfile>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async login(data: { email: string; password: string }): Promise<{ access_token: string; refresh_token: string }> {
    const res = await this.request<{
      access_token: string;
      refresh_token: string;
      token_type: string;
    }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setToken(res.access_token);
    return res;
  }

  async getMe(): Promise<UserProfile> {
    return this.request<UserProfile>('/api/v1/auth/me');
  }

  logout() {
    this.setToken(null);
  }

  // --- Projects ---
  async listProjects(): Promise<ProjectSummary[]> {
    return this.request<ProjectSummary[]>('/api/v1/projects');
  }

  async createProject(data: { name: string; description?: string }): Promise<ProjectSummary> {
    return this.request<ProjectSummary>('/api/v1/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getProject(projectId: string): Promise<ProjectSummary> {
    return this.request<ProjectSummary>(`/api/v1/projects/${projectId}`);
  }

  async deleteProject(projectId: string): Promise<void> {
    return this.request<void>(`/api/v1/projects/${projectId}`, {
      method: 'DELETE',
    });
  }

  // --- Evidence Files ---
  async listEvidence(projectId: string): Promise<EvidenceItem[]> {
    return this.request<EvidenceItem[]>(`/api/v1/projects/${projectId}/evidence`);
  }

  async uploadEvidence(projectId: string, file: File): Promise<EvidenceItem> {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<EvidenceItem>(`/api/v1/projects/${projectId}/evidence`, {
      method: 'POST',
      body: formData,
    });
  }

  async uploadEvidenceBatch(projectId: string, files: File[]): Promise<EvidenceItem[]> {
    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    return this.request<EvidenceItem[]>(`/api/v1/projects/${projectId}/evidence/batch`, {
      method: 'POST',
      body: formData,
    });
  }

  async analyzeEvidence(projectId: string): Promise<{ analyzed_count: number; valid_count: number }> {
    return this.request<{ analyzed_count: number; valid_count: number }>(
      `/api/v1/projects/${projectId}/evidence/analyze`,
      { method: 'POST' }
    );
  }

  async analyzeEvidenceFull(projectId: string): Promise<EvidenceAnalysisFullResponse> {
    return this.request<EvidenceAnalysisFullResponse>(
      `/api/v1/projects/${projectId}/evidence/analyze`,
      { method: 'POST' }
    );
  }

  async getCoverageReport(projectId: string): Promise<CoverageReportResponse> {
    return this.request<CoverageReportResponse>(
      `/api/v1/projects/${projectId}/evidence/coverage`
    );
  }

  async getCaptureGuidance(
    projectId: string,
    profile = 'accurate',
    category = 'tools',
    inputType = 'photos'
  ): Promise<CaptureGuidanceResponse> {
    return this.request<CaptureGuidanceResponse>(
      `/api/v1/projects/${projectId}/evidence/guidance?profile=${profile}&category=${category}&input_type=${inputType}`
    );
  }

  async updateTargetObject(
    projectId: string,
    evidenceId: string,
    data: { label: string; category?: string; bbox?: number[]; notes?: string }
  ): Promise<ObjectRecognitionResponse> {
    return this.request<ObjectRecognitionResponse>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/target`,
      {
        method: 'PUT',
        body: JSON.stringify(data),
      }
    );
  }

  async recognizeObject(projectId: string, evidenceId: string): Promise<ObjectRecognitionResponse> {
    return this.request<ObjectRecognitionResponse>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/recognize`,
      { method: 'POST' }
    );
  }

  async segmentObject(projectId: string, evidenceId: string): Promise<{
    mask_storage_path: string;
    foreground_coverage: number;
  }> {
    return this.request<{ mask_storage_path: string; foreground_coverage: number }>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/segment`,
      { method: 'POST' }
    );
  }

  async deleteEvidence(projectId: string, evidenceId: string): Promise<{ message: string; evidence_id: string }> {
    return this.request<{ message: string; evidence_id: string }>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}`,
      { method: 'DELETE' }
    );
  }

  async deleteEvidenceBatch(
    projectId: string,
    evidenceIds: string[]
  ): Promise<{ deleted_count: number; deleted_ids: string[]; message: string }> {
    return this.request<{ deleted_count: number; deleted_ids: string[]; message: string }>(
      `/api/v1/projects/${projectId}/evidence/batch-delete`,
      {
        method: 'POST',
        body: JSON.stringify({ evidence_ids: evidenceIds }),
      }
    );
  }

  async getEvidenceMetadata(projectId: string, evidenceId: string): Promise<EvidenceMetadataFull> {
    return this.request<EvidenceMetadataFull>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/metadata`
    );
  }

  async getEvidenceConsistency(projectId: string): Promise<CrossEvidenceAnalysis> {
    return this.request<CrossEvidenceAnalysis>(
      `/api/v1/projects/${projectId}/evidence/consistency`
    );
  }

  async getEvidenceDownloadUrl(
    projectId: string,
    evidenceId: string
  ): Promise<{ evidence_id: string; download_url: string }> {
    return this.request<{ evidence_id: string; download_url: string }>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/download`
    );
  }

  async editEvidenceMask(
    projectId: string,
    evidenceId: string,
    action: 'invert' | 'erode' | 'dilate' | 'clear',
    kernelSize: number = 5
  ): Promise<MaskEditResult> {
    return this.request<MaskEditResult>(
      `/api/v1/projects/${projectId}/evidence/${evidenceId}/mask/edit`,
      {
        method: 'POST',
        body: JSON.stringify({ action, kernel_size: kernelSize }),
      }
    );
  }

  // --- Reconstruction Profiles & Jobs ---
  async getProfiles(): Promise<Record<string, any>> {
    return this.request<Record<string, any>>('/api/v1/reconstruction/profiles');
  }

  async estimateJob(
    projectId: string,
    data: { engine_mode: string; quality_profile: string; evidence_ids?: string[] }
  ): Promise<{ estimated_seconds: number; estimated_vram_gb: number; recommended_hardware: string }> {
    return this.request<{ estimated_seconds: number; estimated_vram_gb: number; recommended_hardware: string }>(
      `/api/v1/projects/${projectId}/jobs/estimate`,
      {
        method: 'POST',
        body: JSON.stringify(data),
      }
    );
  }

  async submitJob(
    projectId: string,
    data: {
      engine_mode: string;
      quality_profile: string;
      evidence_ids?: string[];
      consent_approximate_completion?: boolean;
      parameters?: Record<string, any>;
    }
  ): Promise<ReconstructionJob> {
    return this.request<ReconstructionJob>(`/api/v1/projects/${projectId}/jobs`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async listJobs(projectId: string): Promise<ReconstructionJob[]> {
    return this.request<ReconstructionJob[]>(`/api/v1/projects/${projectId}/jobs`);
  }

  async getJob(projectId: string, jobId: string): Promise<ReconstructionJob> {
    return this.request<ReconstructionJob>(`/api/v1/projects/${projectId}/jobs/${jobId}`);
  }

  async cancelJob(projectId: string, jobId: string): Promise<{ message: string }> {
    return this.request<{ message: string }>(`/api/v1/projects/${projectId}/jobs/${jobId}/cancel`, {
      method: 'POST',
    });
  }

  async retryJob(projectId: string, jobId: string): Promise<ReconstructionJob> {
    return this.request<ReconstructionJob>(`/api/v1/projects/${projectId}/jobs/${jobId}/retry`, {
      method: 'POST',
    });
  }

  getJobStreamUrl(projectId: string, jobId: string): string {
    const token = this.getToken();
    return `${API_BASE}/api/v1/projects/${projectId}/jobs/${jobId}/stream${token ? `?token=${token}` : ''}`;
  }

  // --- Assets ---
  async listAssets(projectId: string): Promise<AssetRecord[]> {
    return this.request<AssetRecord[]>(`/api/v1/projects/${projectId}/assets`);
  }

  async getAsset(projectId: string, assetId: string): Promise<AssetRecord> {
    return this.request<AssetRecord>(`/api/v1/projects/${projectId}/assets/${assetId}`);
  }

  getAssetDownloadUrl(projectId: string, assetId: string): string {
    const token = this.getToken();
    return `${API_BASE}/api/v1/projects/${projectId}/assets/${assetId}/download${token ? `?token=${token}` : ''}`;
  }

  async getAssetProvenance(projectId: string, assetId: string): Promise<AssetProvenance> {
    return this.request<AssetProvenance>(`/api/v1/projects/${projectId}/assets/${assetId}/provenance`);
  }

  async getMeshDiagnostics(projectId: string, assetId: string): Promise<MeshDiagnostics> {
    return this.request<MeshDiagnostics>(`/api/v1/projects/${projectId}/assets/${assetId}/diagnostics`);
  }

  async createAssetRevision(
    projectId: string,
    assetId: string,
    data: {
      name?: string;
      transforms?: Record<string, number>;
      material_overrides?: Record<string, any>;
      manually_edited_ratio?: number;
      modified_glb_base64?: string;
    }
  ): Promise<AssetRevision> {
    return this.request<AssetRevision>(`/api/v1/projects/${projectId}/assets/${assetId}/revisions`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async listAssetRevisions(projectId: string, assetId: string): Promise<AssetRevision[]> {
    return this.request<AssetRevision[]>(`/api/v1/projects/${projectId}/assets/${assetId}/revisions`);
  }

  async restoreAsset(projectId: string, assetId: string): Promise<AssetRecord> {
    return this.request<AssetRecord>(`/api/v1/projects/${projectId}/assets/${assetId}/restore`, {
      method: 'POST',
    });
  }

  async editAssetGeometry(
    projectId: string,
    assetId: string,
    data: {
      operation: string;
      face_indices?: number[];
      vertex_indices?: number[];
      smoothing_factor?: number;
      target_face_count?: number;
    }
  ): Promise<AssetRecord> {
    return this.request<AssetRecord>(`/api/v1/projects/${projectId}/assets/${assetId}/geometry`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // --- Asset Exports & Integrations (Phase 10) ---
  async getExportPresets(projectId: string, assetId: string): Promise<ExportPresetsResponse> {
    return this.request<ExportPresetsResponse>(
      `/api/v1/projects/${projectId}/assets/${assetId}/exports/presets`
    );
  }

  async createAssetExport(
    projectId: string,
    assetId: string,
    data: AssetExportRequestPayload
  ): Promise<AssetExportPackageResponse> {
    return this.request<AssetExportPackageResponse>(
      `/api/v1/projects/${projectId}/assets/${assetId}/exports`,
      {
        method: 'POST',
        body: JSON.stringify(data),
      }
    );
  }

  async listAssetExports(
    projectId: string,
    assetId: string
  ): Promise<AssetExportPackageResponse[]> {
    return this.request<AssetExportPackageResponse[]>(
      `/api/v1/projects/${projectId}/assets/${assetId}/exports`
    );
  }

  async getHardwareTelemetry(): Promise<HardwareTelemetry> {
    return this.request<HardwareTelemetry>('/api/v1/telemetry/hardware');
  }

  async disambiguateScene(projectId: string): Promise<MultiObjectDisambiguationReport> {
    return this.request<MultiObjectDisambiguationReport>(
      `/api/v1/projects/${projectId}/evidence/disambiguate`,
      { method: 'POST' }
    );
  }

  async getPhysicalTraits(projectId: string, evidenceId?: string): Promise<PhysicalTraitAuditReport> {
    const url = `/api/v1/projects/${projectId}/evidence/physical-traits${
      evidenceId ? `?evidence_id=${encodeURIComponent(evidenceId)}` : ''
    }`;
    return this.request<PhysicalTraitAuditReport>(url);
  }

  async submitMultiInstanceJobs(
    projectId: string,
    instances: DisambiguatedInstance[],
    options?: { quality_profile?: string; engine_mode?: string; device_preference?: string }
  ): Promise<ReconstructionJob[]> {
    return this.request<ReconstructionJob[]>(
      `/api/v1/projects/${projectId}/jobs/multi-instance`,
      {
        method: 'POST',
        body: JSON.stringify({
          instances,
          quality_profile: options?.quality_profile || 'balanced',
          engine_mode: options?.engine_mode || 'single_image',
          device_preference: options?.device_preference || 'auto',
        }),
      }
    );
  }

  async getAssetCoverage(projectId: string, assetId: string): Promise<MissingSurfaceReport> {
    return this.request<MissingSurfaceReport>(
      `/api/v1/projects/${projectId}/assets/${assetId}/coverage`
    );
  }

  async correctAssetMaterials(
    projectId: string,
    assetId: string,
    request: MaterialCorrectionRequest
  ): Promise<Record<string, any>> {
    return this.request<Record<string, any>>(
      `/api/v1/projects/${projectId}/assets/${assetId}/materials/correct`,
      {
        method: 'POST',
        body: JSON.stringify(request),
      }
    );
  }

  getExportDownloadUrl(projectId: string, assetId: string, exportId: string): string {
    const token = this.getToken();
    return `${API_BASE}/api/v1/projects/${projectId}/assets/${assetId}/exports/${exportId}/download${
      token ? `?token=${token}` : ''
    }`;
  }
}

export interface AssetExportRequestPayload {
  preset?: string;
  formats: string[];
  coordinate_system?: string;
  unit_scale?: string;
  texture_resolution?: number;
  include_lods?: boolean;
  include_orm_texture?: boolean;
  include_blender_script?: boolean;
  revision_id?: string;
}

export interface AssetExportPackageResponse {
  export_id: string;
  asset_id: string;
  project_id: string;
  package_filename: string;
  file_size_bytes: number;
  download_url: string;
  formats: string[];
  preset: string;
  manifest: Record<string, any>;
  created_at: string;
}

export interface ExportPresetsResponse {
  presets: Record<string, any>;
  supported_formats: string[];
  unit_scales: string[];
  coordinate_conventions: string[];
}

export interface HardwareTelemetry {
  timestamp: string;
  host_cpu: {
    cpu_count_logical: number;
    cpu_count_physical: number;
    cpu_usage_pct: number;
    ram_total_mb: number;
    ram_available_mb: number;
    ram_used_pct: number;
  };
  gpu: {
    available: boolean;
    device_name?: string;
    device_count: number;
    total_vram_mb: number;
    free_vram_mb: number;
    used_vram_mb: number;
    vram_used_pct: number;
    gpu_utilization_pct: number;
    memory_utilization_pct: number;
    temperature_c?: number;
    power_watts?: number;
    power_limit_watts?: number;
    is_low_vram: boolean;
    driver_version?: string;
  };
  system: {
    device_recommendation: string;
    low_vram_safeguard: boolean;
    active_queues: string[];
    concurrency_limits: Record<string, number>;
  };
}

export interface DisambiguatedInstance {
  instance_id: string;
  label: string;
  category?: string;
  bounding_box_2d: [number, number, number, number];
  confidence: number;
  evidence_ids: string[];
  cross_view_bboxes?: Record<string, [number, number, number, number]>;
  spatial_isolation_score?: number;
  is_primary_target?: boolean;
}

export interface MultiObjectDisambiguationReport {
  id: string;
  project_id: string;
  total_instances_found: number;
  instances: DisambiguatedInstance[];
  scene_complexity: string;
  cross_view_consistency_score: number;
}

export interface PhysicalTraitAuditReport {
  id: string;
  evidence_id?: string;
  is_reflective: boolean;
  reflectivity_score: number;
  is_transparent: boolean;
  transparency_score: number;
  is_flexible_or_moving: boolean;
  non_rigid_motion_score: number;
  processing_strategy: string;
  capture_warnings: string[];
  recommended_interventions: string[];
}

export interface RecaptureRecommendationItem {
  direction_label: string;
  azimuth_degrees: number;
  elevation_degrees: number;
  recommended_shots: number;
  actionable_tip: string;
}

export interface MissingSurfaceReport {
  id: string;
  asset_id: string;
  total_surface_area_cm2: number;
  observed_surface_area_cm2: number;
  unobserved_surface_area_cm2: number;
  unobserved_ratio: number;
  occluded_regions_count: number;
  recommendations: RecaptureRecommendationItem[];
  selective_refinement_eligible: boolean;
}

export interface MaterialCorrectionRequest {
  roughness_override?: number;
  metallic_override?: number;
  normal_strength_override?: number;
  ao_strength_override?: number;
}

export const apiClient = new ApiClient();
