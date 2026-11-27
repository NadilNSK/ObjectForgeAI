import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        background: '#09090B',
        surface: {
          DEFAULT: '#18181B',
          subdued: '#121215',
          elevated: '#27272A',
          overlay: 'rgba(24, 24, 27, 0.85)',
        },
        border: {
          DEFAULT: '#27272A',
          subtle: '#1F1F23',
          active: '#3F3F46',
          highlight: '#7C3AED',
        },
        primary: {
          DEFAULT: '#7C3AED',
          hover: '#6D28D9',
          light: '#A78BFA',
          subtle: 'rgba(124, 58, 237, 0.15)',
        },
        secondary: {
          DEFAULT: '#06B6D4',
          hover: '#0891B2',
          light: '#67E8F9',
          subtle: 'rgba(6, 182, 212, 0.15)',
        },
      },
      fontFamily: {
        sans: ['var(--font-inter)', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['var(--font-space-grotesk)', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'monospace'],
        display: ['var(--font-space-grotesk)', 'sans-serif'],
      },
      boxShadow: {
        'glow-primary': '0 0 25px -5px rgba(124, 58, 237, 0.35)',
        'glow-secondary': '0 0 25px -5px rgba(6, 182, 212, 0.35)',
        'subtle-card': '0 8px 30px rgba(0, 0, 0, 0.45)',
      },
    },
  },
  plugins: [],
};

export default config;
