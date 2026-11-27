'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Box, LogIn, AlertCircle } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';

export default function LoginPage() {
  const router = useRouter();
  const { login, isLoading, error } = useAuthStore();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    try {
      await login(email.trim(), password);
      router.push('/');
    } catch (err: any) {
      setLocalError(err.message || 'Invalid credentials');
    }
  };

  const handleDemoFill = () => {
    setEmail('engineer@objectforge.ai');
    setPassword('objectforge123');
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6 bg-background">
      <div className="w-full max-w-md bg-surface border border-border p-8 rounded-2xl shadow-2xl space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-primary to-secondary flex items-center justify-center font-bold text-white shadow-glow-primary mx-auto">
            <Box className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-xl font-bold font-display text-white">Sign In to ObjectForge AI</h1>
          <p className="text-xs text-foreground-muted">
            Access physical 3D reconstruction pipelines and asset archives.
          </p>
        </div>

        {(localError || error) && (
          <div className="p-3 rounded-xl bg-rose-950/40 border border-rose-800 text-rose-300 text-xs flex items-center space-x-2">
            <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
            <span>{localError || error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block mb-1.5">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@domain.com"
              className="w-full bg-surface-subdued border border-border rounded-xl px-3.5 py-2 text-xs text-foreground placeholder-foreground-muted focus:outline-none focus:border-primary transition"
            />
          </div>

          <div>
            <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block mb-1.5">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
              className="w-full bg-surface-subdued border border-border rounded-xl px-3.5 py-2 text-xs text-foreground placeholder-foreground-muted focus:outline-none focus:border-primary transition"
            />
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full py-2.5 rounded-xl font-semibold bg-primary hover:bg-primary-hover text-white text-xs shadow-glow-primary transition flex items-center justify-center space-x-2 disabled:opacity-50"
          >
            <LogIn className="w-4 h-4" />
            <span>{isLoading ? 'Signing In...' : 'Sign In'}</span>
          </button>
        </form>

        <div className="border-t border-border pt-4 flex items-center justify-between text-xs text-foreground-muted">
          <button
            type="button"
            onClick={handleDemoFill}
            className="text-secondary hover:underline"
          >
            Use Demo Credentials
          </button>
          <Link href="/register" className="text-primary-light hover:underline">
            Create an Account &rarr;
          </Link>
        </div>
      </div>
    </div>
  );
}
