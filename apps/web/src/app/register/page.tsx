'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Box, UserPlus, AlertCircle } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';

export default function RegisterPage() {
  const router = useRouter();
  const { register, isLoading, error } = useAuthStore();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    try {
      await register(email.trim(), password, fullName.trim() || undefined);
      router.push('/');
    } catch (err: any) {
      setLocalError(err.message || 'Registration failed');
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6 bg-background">
      <div className="w-full max-w-md bg-surface border border-border p-8 rounded-2xl shadow-2xl space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-primary to-secondary flex items-center justify-center font-bold text-white shadow-glow-primary mx-auto">
            <Box className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-xl font-bold font-display text-white">Create Your Account</h1>
          <p className="text-xs text-foreground-muted">
            Join ObjectForge AI to capture, reconstruct, and export real physical assets.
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
              Full Name
            </label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Alex Smith"
              className="w-full bg-surface-subdued border border-border rounded-xl px-3.5 py-2 text-xs text-foreground placeholder-foreground-muted focus:outline-none focus:border-primary transition"
            />
          </div>

          <div>
            <label className="text-[11px] font-semibold text-foreground-muted uppercase tracking-wider block mb-1.5">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@domain.com"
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
            <UserPlus className="w-4 h-4" />
            <span>{isLoading ? 'Creating Account...' : 'Create Account'}</span>
          </button>
        </form>

        <div className="border-t border-border pt-4 text-center text-xs text-foreground-muted">
          <span>Already have an account? </span>
          <Link href="/login" className="text-secondary hover:underline font-medium">
            Sign In &rarr;
          </Link>
        </div>
      </div>
    </div>
  );
}
