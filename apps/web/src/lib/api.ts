/**
 * src/lib/api.ts
 *
 * Lightweight typed API client for communication with ObjectForge AI FastAPI Gateway.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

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

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string>),
    };

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(url, { ...options, headers });

    if (!response.ok) {
      let errorMessage = `HTTP Error ${response.status}`;
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // use default
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  // Health check
  async getHealth() {
    return this.request<{
      status: string;
      version: string;
      services: Record<string, any>;
      system: Record<string, any>;
    }>('/api/health');
  }

  // Authentication
  async register(data: { email: string; password: string; full_name?: string }) {
    return this.request('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async login(data: { email: string; password: string }) {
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

  async getMe() {
    return this.request<{
      id: string;
      email: string;
      full_name?: string;
      is_active: boolean;
    }>('/api/v1/auth/me');
  }

  // Projects
  async listProjects() {
    return this.request<Array<{
      id: string;
      name: string;
      description?: string;
      created_at: string;
    }>>('/api/v1/projects');
  }

  async createProject(data: { name: string; description?: string }) {
    return this.request('/api/v1/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }
}

export const api = new ApiClient();
