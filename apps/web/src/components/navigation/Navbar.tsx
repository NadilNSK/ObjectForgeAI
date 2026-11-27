'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  Box,
  FolderKanban,
  Cpu,
  Database,
  Layers,
  ChevronDown,
  LogOut,
  User,
  Plus,
  Activity,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { useWorkspaceStore } from '@/stores/workspaceStore';
import { apiClient, HealthTelemetry, ProjectSummary } from '@/lib/api-client';

export default function Navbar() {
  const pathname = usePathname();
  const { user, isAuthenticated, logout } = useAuthStore();
  const { activeProject, setActiveProject } = useWorkspaceStore();

  const [health, setHealth] = useState<HealthTelemetry | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [isProjectDropdownOpen, setIsProjectDropdownOpen] = useState(false);
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);

  useEffect(() => {
    // Poll system health
    const fetchHealth = async () => {
      try {
        const data = await apiClient.getHealth();
        setHealth(data);
      } catch {
        // Backend might be offline
      }
    };
    fetchHealth();
    const interval = setInterval(fetchHealth, 15000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (isAuthenticated) {
      apiClient
        .listProjects()
        .then((data) => {
          setProjects(data);
          if (!activeProject && data.length > 0) {
            setActiveProject(data[0]);
          }
        })
        .catch(() => {});
    }
  }, [isAuthenticated, activeProject, setActiveProject]);

  const allServicesHealthy =
    health?.services.postgres && health?.services.redis && health?.services.minio;

  return (
    <header className="border-b border-border bg-background/95 backdrop-blur-md sticky top-0 z-50 h-14 select-none">
      <div className="max-w-[1920px] mx-auto px-4 h-full flex items-center justify-between">
        {/* Left Section: Brand & Project Breadcrumb */}
        <div className="flex items-center space-x-6">
          <Link href="/" className="flex items-center space-x-2.5 group">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-primary to-secondary flex items-center justify-center font-bold text-white shadow-glow-primary transition group-hover:scale-105">
              <Box className="w-4 h-4 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="font-display font-bold text-sm tracking-tight text-white flex items-center gap-1.5">
                ObjectForge <span className="text-secondary text-xs uppercase px-1 py-0.2 rounded bg-secondary/15">AI</span>
              </span>
              <span className="text-[10px] text-foreground-muted -mt-0.5 tracking-wider font-mono">
                STUDIO v0.4
              </span>
            </div>
          </Link>

          <div className="hidden md:flex items-center space-x-2 text-border">
            <span>/</span>
            {/* Project Selector Dropdown */}
            <div className="relative">
              <button
                onClick={() => setIsProjectDropdownOpen(!isProjectDropdownOpen)}
                className="flex items-center space-x-2 px-2.5 py-1 rounded-lg bg-surface hover:bg-surface-elevated text-xs font-medium text-foreground transition border border-border"
              >
                <FolderKanban className="w-3.5 h-3.5 text-primary-light" />
                <span className="truncate max-w-[140px]">
                  {activeProject ? activeProject.name : 'Select Project'}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-foreground-muted" />
              </button>

              {isProjectDropdownOpen && (
                <div className="absolute left-0 mt-1.5 w-56 bg-surface border border-border rounded-xl shadow-2xl p-1 z-50">
                  <div className="text-[11px] font-semibold text-foreground-muted px-2.5 py-1.5 uppercase tracking-wider">
                    Your Projects
                  </div>
                  <div className="max-h-48 overflow-y-auto space-y-0.5">
                    {projects.map((p) => (
                      <button
                        key={p.id}
                        onClick={() => {
                          setActiveProject(p);
                          setIsProjectDropdownOpen(false);
                        }}
                        className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs flex items-center justify-between transition ${
                          activeProject?.id === p.id
                            ? 'bg-primary/20 text-white font-medium'
                            : 'text-foreground hover:bg-surface-elevated'
                        }`}
                      >
                        <span className="truncate">{p.name}</span>
                        {activeProject?.id === p.id && <span className="w-1.5 h-1.5 rounded-full bg-secondary" />}
                      </button>
                    ))}
                    {projects.length === 0 && (
                      <p className="text-xs text-foreground-muted px-2.5 py-2">No projects found</p>
                    )}
                  </div>
                  <div className="border-t border-border mt-1 pt-1">
                    <Link
                      href="/projects"
                      onClick={() => setIsProjectDropdownOpen(false)}
                      className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs text-secondary hover:bg-secondary/10 flex items-center space-x-1.5"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Manage All Projects</span>
                    </Link>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="hidden lg:flex items-center space-x-1 text-xs font-medium text-foreground-muted">
            <Link
              href="/"
              className={`px-3 py-1.5 rounded-lg transition ${
                pathname === '/' ? 'text-white bg-surface-elevated' : 'hover:text-white hover:bg-surface'
              }`}
            >
              Workspace
            </Link>
            <Link
              href="/projects"
              className={`px-3 py-1.5 rounded-lg transition ${
                pathname === '/projects' ? 'text-white bg-surface-elevated' : 'hover:text-white hover:bg-surface'
              }`}
            >
              Assets & Evidence
            </Link>
            <Link
              href="/jobs"
              className={`px-3 py-1.5 rounded-lg transition ${
                pathname === '/jobs' ? 'text-white bg-surface-elevated' : 'hover:text-white hover:bg-surface'
              }`}
            >
              Reconstruction Queue
            </Link>
          </nav>
        </div>

        {/* Right Section: System Health Telemetry & Auth */}
        <div className="flex items-center space-x-3">
          {/* Health Telemetry Badge */}
          <div className="hidden sm:flex items-center space-x-2 bg-surface border border-border px-2.5 py-1 rounded-lg text-xs">
            <span
              className={`w-2 h-2 rounded-full ${
                allServicesHealthy ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)]' : 'bg-amber-500'
              }`}
            />
            <span className="text-[11px] font-mono text-foreground-muted">
              {health?.system.cuda_available ? (
                <span className="text-emerald-400 font-medium">GPU: {health.system.device_name}</span>
              ) : (
                <span className="text-foreground-muted">CPU: {health?.system.cpu_cores || 8} Cores</span>
              )}
            </span>
          </div>

          {/* Auth Controls */}
          {isAuthenticated && user ? (
            <div className="relative">
              <button
                onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                className="flex items-center space-x-2 bg-surface border border-border px-2.5 py-1 rounded-lg text-xs hover:bg-surface-elevated transition"
              >
                <div className="w-5 h-5 rounded-full bg-primary flex items-center justify-center text-[10px] font-bold text-white">
                  {user.email.slice(0, 1).toUpperCase()}
                </div>
                <span className="truncate max-w-[100px] text-foreground font-medium">
                  {user.full_name || user.email.split('@')[0]}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-foreground-muted" />
              </button>

              {isUserMenuOpen && (
                <div className="absolute right-0 mt-1.5 w-48 bg-surface border border-border rounded-xl shadow-2xl p-1 z-50">
                  <div className="px-2.5 py-2 border-b border-border">
                    <p className="text-xs font-semibold text-white truncate">{user.email}</p>
                    <p className="text-[10px] text-foreground-muted font-mono">
                      {user.is_superuser ? 'Superuser' : 'Standard Member'}
                    </p>
                  </div>
                  <button
                    onClick={() => {
                      logout();
                      setIsUserMenuOpen(false);
                    }}
                    className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs text-rose-400 hover:bg-rose-500/10 flex items-center space-x-2 mt-1"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>Sign Out</span>
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center space-x-2">
              <Link
                href="/login"
                className="text-xs font-medium text-foreground-muted hover:text-white px-3 py-1.5 rounded-lg hover:bg-surface transition"
              >
                Sign In
              </Link>
              <Link
                href="/register"
                className="text-xs font-semibold bg-primary hover:bg-primary-hover text-white px-3 py-1.5 rounded-lg shadow-glow-primary transition"
              >
                Register
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
