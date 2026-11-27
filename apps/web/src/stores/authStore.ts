import { create } from 'zustand';
import { apiClient, UserProfile } from '@/lib/api-client';

interface AuthState {
  user: UserProfile | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName?: string) => Promise<void>;
  logout: () => void;
  checkAuth: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: typeof window !== 'undefined' ? localStorage.getItem('objectforge_token') : null,
  isAuthenticated: false,
  isLoading: true,
  error: null,

  login: async (email: string, password: string) => {
    set({ isLoading: true, error: null });
    try {
      const res = await apiClient.login({ email, password });
      const user = await apiClient.getMe();
      set({
        token: res.access_token,
        user,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (err: any) {
      set({
        isLoading: false,
        error: err.message || 'Failed to authenticate',
        isAuthenticated: false,
      });
      throw err;
    }
  },

  register: async (email: string, password: string, fullName?: string) => {
    set({ isLoading: true, error: null });
    try {
      await apiClient.register({ email, password, full_name: fullName });
      // Automatically log in after registration
      const res = await apiClient.login({ email, password });
      const user = await apiClient.getMe();
      set({
        token: res.access_token,
        user,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (err: any) {
      set({
        isLoading: false,
        error: err.message || 'Registration failed',
      });
      throw err;
    }
  },

  logout: () => {
    apiClient.logout();
    set({
      user: null,
      token: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,
    });
  },

  checkAuth: async () => {
    const token = apiClient.getToken();
    if (!token) {
      set({ isLoading: false, isAuthenticated: false, user: null });
      return;
    }

    try {
      const user = await apiClient.getMe();
      set({ user, isAuthenticated: true, isLoading: false, token });
    } catch {
      apiClient.logout();
      set({ user: null, isAuthenticated: false, isLoading: false, token: null });
    }
  },
}));
