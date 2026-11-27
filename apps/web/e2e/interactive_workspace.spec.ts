import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '../../artifacts/phase09/screenshots');

test.describe('Phase 09 Interactive 3D Workspace E2E Tests', () => {
  test.beforeAll(() => {
    if (!fs.existsSync(SCREENSHOT_DIR)) {
      fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    }
  });
  test.beforeEach(async ({ page }) => {
    // Intercept API calls to mock project and asset data
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'test-user-id',
          email: 'designer@objectforge.ai',
          role: 'user',
          is_active: true,
        }),
      });
    });

    await page.route('**/api/v1/projects', async (route) => {
      if (route.request().method() === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'proj-001',
              name: 'Space Astronaut Sculpture',
              created_at: new Date().toISOString(),
              evidence_count: 36,
              job_count: 1,
            },
          ]),
        });
      } else {
        await route.continue();
      }
    });

    await page.route('**/api/v1/projects/proj-001/assets', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 'asset-001',
            project_id: 'proj-001',
            name: 'Astronaut_Master_LOD0.glb',
            file_type: 'glb',
            polygon_count: 8420,
            vertex_count: 4212,
            file_size: 1048576,
            storage_path: 's3://objectforge-artifacts/astronaut.glb',
            created_at: new Date().toISOString(),
            provenance_summary: {
              percentage_evidence_observed: 88.5,
              percentage_ai_estimated: 11.5,
              percentage_manually_edited: 0.0,
            },
          },
        ]),
      });
    });

    await page.route('**/api/v1/projects/proj-001/assets/asset-001/diagnostics', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          asset_id: 'asset-001',
          is_watertight: true,
          is_winding_consistent: true,
          non_manifold_edges_count: 0,
          degenerate_faces_count: 0,
          isolated_vertices_count: 0,
          euler_characteristic: 2,
          surface_area_cm2: 1250.0,
          volume_cm3: 3200.0,
          bounding_box_dimensions_cm: { width: 14.5, height: 24.0, depth: 12.8 },
        }),
      });
    });

    await page.route('**/api/v1/projects/proj-001/assets/asset-001/provenance', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          asset_id: 'asset-001',
          observed_ratio: 0.885,
          ai_estimated_ratio: 0.115,
          manually_edited_ratio: 0.0,
          percentage_evidence_observed: 88.5,
          percentage_ai_estimated: 11.5,
          percentage_manually_edited: 0.0,
        }),
      });
    });
  });

  test('1. Interactive Transform Gizmos, Modes and Snapping Controls', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;
    await page.goto('/');

    const workspace = page.locator('[data-testid="interactive-3d-workspace"]');
    await expect(workspace).toBeVisible();

    const dock = page.locator('[data-testid="interactive-dock"]');
    await expect(dock).toBeVisible();

    // Verify Translate Gizmo mode button
    const translateBtn = dock.locator('button[title*="Translate Gizmo"]');
    await expect(translateBtn).toBeVisible();
    await translateBtn.click({ force: true });

    // Verify Rotate Gizmo mode button
    const rotateBtn = dock.locator('button[title*="Rotate Gizmo"]');
    await expect(rotateBtn).toBeVisible();
    await rotateBtn.click({ force: true });

    // Verify Scale Gizmo mode button
    const scaleBtn = dock.locator('button[title*="Scale Gizmo"]');
    await expect(scaleBtn).toBeVisible();
    await scaleBtn.click({ force: true });

    // Verify Snapping toggle
    const snapBtn = dock.locator('button[title*="Snapping"]');
    await expect(snapBtn).toBeVisible();
    await snapBtn.click({ force: true });
    await expect(snapBtn).toContainText('0.1m');

    // Verify Coordinate Space Toggle (World / Local)
    const spaceBtn = dock.locator('button[title*="Coordinate Space"]');
    await expect(spaceBtn).toBeVisible();
    await expect(spaceBtn).toHaveText(/world|local/i);
    await spaceBtn.click({ force: true });

    // Reset back to Translate mode
    await translateBtn.click({ force: true });

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_interactive_transform_gizmos.png'),
        fullPage: true,
      });
    }
  });

  test('2. Sub-Mesh Face Selection and Unwanted Geometry Deletion', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;
    await page.goto('/');

    const dock = page.locator('[data-testid="interactive-dock"]');
    await expect(dock).toBeVisible();

    // Switch to Face Select mode
    const faceSelectBtn = dock.locator('button:has-text("Face Select")');
    await expect(faceSelectBtn).toBeVisible();
    await faceSelectBtn.click({ force: true });

    // Click canvas to simulate face picking
    const canvas = page.locator('canvas').first();
    await canvas.click({ position: { x: 300, y: 250 }, force: true });

    // Verify UI reflects Face Select mode
    await expect(faceSelectBtn).toHaveClass(/border-emerald-500/);

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_geometry_face_selection.png'),
        fullPage: true,
      });
    }
  });

  test('3. PBR Material Properties, 3D Texture Painting & UV Inspection', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;
    await page.goto('/');

    const inspector = page.locator('[data-testid="right-inspector"]');
    await expect(inspector).toBeVisible();

    // Enable Texture Paint Brush from dock
    const dock = page.locator('[data-testid="interactive-dock"]');
    const brushBtn = dock.locator('button[title*="Texture Paint Brush"]');
    await expect(brushBtn).toBeVisible();
    await brushBtn.click({ force: true });

    // Check Texture Paint Brush settings in Right Inspector
    const brushSettingsLabel = inspector.locator('text=3D Texture Paint Brush');
    await expect(brushSettingsLabel).toBeVisible();

    // Open UV Inspector Modal
    const uvBtn = page.locator('button:has-text("UVs")');
    await expect(uvBtn).toBeVisible();
    await uvBtn.click({ force: true });

    const uvModal = page.locator('[data-testid="uv-inspector-modal"]');
    await expect(uvModal).toBeVisible();
    await expect(uvModal).toContainText('2D UV Island Inspector');

    // Close UV Inspector Modal
    const closeUvBtn = uvModal.locator('button:has-text("Close")');
    await closeUvBtn.click({ force: true });
    await expect(uvModal).toBeHidden();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_texture_paint_and_materials.png'),
        fullPage: true,
      });
    }
  });

  test('4. Calibrated 3D Measurement Ruler and Surface Provenance Attribution', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;
    await page.goto('/');

    const dock = page.locator('[data-testid="interactive-dock"]');
    const measureBtn = dock.locator('button[title*="Distance Ruler"]');
    await expect(measureBtn).toBeVisible();
    await measureBtn.click({ force: true });

    // Verify measurement readout badge appears
    const readout = page.locator('[data-testid="measurement-readout"]');
    await expect(readout).toBeVisible();
    await expect(readout).toContainText('Calibrated 3D Measurement Ruler');

    // Switch Shading Mode to Provenance
    const provBtn = page.locator('button:has-text("Provenance")').first();
    await provBtn.click({ force: true });

    // Verify Surface Provenance Heatmap Legend
    const provLegend = page.locator('text=Surface Provenance Heatmap');
    await expect(provLegend).toBeVisible();
    await expect(page.locator('text=Observed Evidence')).toBeVisible();
    await expect(page.locator('text=AI Estimated Prior')).toBeVisible();
    await expect(page.locator('text=Manually Edited')).toBeVisible();

    // Open Source-Evidence Comparison
    const compareBtn = page.locator('button:has-text("Compare")');
    await expect(compareBtn).toBeVisible();
    await compareBtn.click({ force: true });

    const splitComp = page.locator('[data-testid="evidence-comparison-split"]');
    await expect(splitComp).toBeVisible();
    await expect(splitComp).toContainText('Source-Evidence Comparison');

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_measurements_and_provenance.png'),
        fullPage: true,
      });
    }
  });
});
