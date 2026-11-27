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
  file_name: string;
  file_type: string;
  file_size: number;
  storage_path: string;
  camera_metadata?: Record<string, any>;
  quality_score?: number;
  blur_metric?: number;
  exposure_metric?: number;
  is_valid_evidence: boolean;
  rejection_reason?: string;
  created_at: string;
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
  quality_profile: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';
  current_stage?: string;
  progress_percent: number;
  stage_message?: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  created_at: string;
  metadata_json?: Record<string, any>;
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
    provenance_hash?: string;
    engine_used?: string;
  };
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

  async getAssetProvenance(projectId: string, assetId: string): Promise<Record<string, any>> {
    return this.request<Record<string, any>>(`/api/v1/projects/${projectId}/assets/${assetId}/provenance`);
  }
}

export const apiClient = new ApiClient();
