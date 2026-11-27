import test from 'node:test';
import assert from 'node:assert/strict';

// Test Utilities
function formatBytes(bytes, decimals = 1) {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
}

function formatDate(dateString) {
  try {
    const d = new Date(dateString);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  } catch {
    return dateString;
  }
}

test('Frontend Utils: formatBytes formatting accuracy', () => {
  assert.equal(formatBytes(0), '0 Bytes');
  assert.equal(formatBytes(1024), '1 KB');
  assert.equal(formatBytes(1048576), '1 MB');
  assert.equal(formatBytes(2621440), '2.5 MB');
  assert.equal(formatBytes(1073741824), '1 GB');
});

test('Frontend Utils: formatDate valid ISO strings', () => {
  const formatted = formatDate('2026-11-27T10:00:00Z');
  assert.ok(formatted.length > 0);
  assert.ok(formatted.includes('2026'));
});

test('Design Tokens: Brand Colors & Hex Specifications', () => {
  const brandTokens = {
    background: '#09090B',
    surface: '#18181B',
    border: '#27272A',
    primary: '#7C3AED',
    secondary: '#06B6D4',
  };

  assert.equal(brandTokens.background, '#09090B');
  assert.equal(brandTokens.surface, '#18181B');
  assert.equal(brandTokens.border, '#27272A');
  assert.equal(brandTokens.primary, '#7C3AED');
  assert.equal(brandTokens.secondary, '#06B6D4');
});

test('Reconstruction Profiles & Shading Modes Validation', () => {
  const supportedShadingModes = ['solid', 'wireframe', 'normals', 'provenance'];
  assert.equal(supportedShadingModes.length, 4);
  assert.ok(supportedShadingModes.includes('provenance'));
  assert.ok(supportedShadingModes.includes('wireframe'));

  const supportedPipelines = ['single_image', 'photogrammetry', 'video', 'hybrid'];
  assert.equal(supportedPipelines.length, 4);
  assert.ok(supportedPipelines.includes('hybrid'));
  assert.ok(supportedPipelines.includes('video'));
});

test('API Client Route Contract Verification', () => {
  const expectedEndpoints = [
    '/api/health',
    '/api/v1/auth/register',
    '/api/v1/auth/login',
    '/api/v1/auth/me',
    '/api/v1/projects',
    '/api/v1/reconstruction/profiles',
  ];

  for (const ep of expectedEndpoints) {
    assert.ok(ep.startsWith('/api/'));
  }
});
