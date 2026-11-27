import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const rootDir = fs.existsSync(path.resolve(process.cwd(), 'artifacts'))
  ? process.cwd()
  : path.resolve(process.cwd(), '../../');
const SCREENSHOT_DIR = path.resolve(rootDir, 'artifacts/phase10/screenshots');

test.describe('Phase 10 Production Asset Export Centre & WebGL Embed E2E Tests', () => {
  test.beforeAll(() => {
    if (!fs.existsSync(SCREENSHOT_DIR)) {
      fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    }
  });

  test.beforeEach(async ({ page }) => {
    // Intercept auth/me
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

    // Intercept projects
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

    // Intercept project assets
    await page.route('**/api/v1/projects/*/assets', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 'asset-001',
            project_id: 'proj-001',
            name: 'Astronaut_Master_LOD0.glb',
            format: 'glb',
            polygon_count: 8420,
            vertex_count: 4212,
            file_size: 1048576,
            storage_path: 's3://objectforge-artifacts/astronaut.glb',
            created_at: new Date().toISOString(),
            provenance_summary: {
              percentage_evidence_observed: 91.2,
              percentage_ai_estimated: 8.8,
              percentage_manually_edited: 0.0,
            },
            metadata_json: {},
          },
        ]),
      });
    });

    // Intercept mesh diagnostics
    await page.route('**/api/v1/projects/*/assets/*/diagnostics', async (route) => {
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
          bounding_box_dimensions_cm: { width: 15.0, height: 22.0, depth: 14.5 },
        }),
      });
    });

    // Intercept export presets
    await page.route('**/api/v1/projects/*/assets/*/exports/presets', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          presets: {
            blender: { formats: ['blend', 'glb', 'obj'], coordinate_system: 'y_up', unit_scale: 'meters' },
            unreal: { formats: ['fbx', 'glb'], coordinate_system: 'z_up', unit_scale: 'centimeters' },
            unity: { formats: ['fbx', 'glb'], coordinate_system: 'y_up', unit_scale: 'meters' },
            printing_3d: { formats: ['stl', 'obj'], coordinate_system: 'z_up', unit_scale: 'millimeters' },
            web_lod: { formats: ['glb', 'gltf'], coordinate_system: 'y_up', unit_scale: 'meters' },
            apple_arkit: { formats: ['usdz', 'glb'], coordinate_system: 'y_up', unit_scale: 'meters' },
          },
          supported_formats: ['glb', 'gltf', 'obj', 'fbx', 'blend', 'stl', 'ply', 'usdz'],
        }),
      });
    });

    // Intercept export creation
    await page.route('**/api/v1/projects/*/assets/*/exports', async (route) => {
      if (route.request().method() === 'POST') {
        const body = JSON.parse(route.request().postData() || '{}');
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({
            export_id: 'exp-hero-999',
            asset_id: 'asset-001',
            project_id: 'proj-001',
            package_filename: 'hero_astronaut_unreal_bundle.zip',
            file_size_bytes: 4850000,
            download_url: 'http://localhost:8000/api/v1/projects/proj-001/assets/asset-001/exports/exp-hero-999/download',
            formats: body.formats || ['fbx', 'glb'],
            preset: body.preset || 'unreal',
            manifest: {
              packaged_files: [
                'models/hero_astronaut.fbx',
                'models/hero_astronaut.glb',
                'models/hero_astronaut_lod1.glb',
                'textures/texture_orm.png',
                'textures/texture_albedo.png',
                'manifest.json',
                'provenance.json',
                'validation_report.json',
              ],
            },
            created_at: new Date().toISOString(),
          }),
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([]),
        });
      }
    });
  });

  test('1. Open Export Centre modal and inspect destination presets', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    // Right inspector should have Export button
    const exportBtn = page.locator('[data-testid="open-export-centre-btn"]');
    await expect(exportBtn).toBeVisible();
    await exportBtn.click();

    // Export Centre modal should open
    const modal = page.locator('[data-testid="export-centre-modal"]');
    await expect(modal).toBeVisible();

    // Verify preset buttons exist
    await expect(modal.locator('button:has-text("Unreal Engine 5")')).toBeVisible();
    await expect(modal.locator('button:has-text("DCC Studio")')).toBeVisible();
    await expect(modal.locator('button:has-text("3D Printing & CAD")')).toBeVisible();
    await expect(modal.locator('button:has-text("Web & E-Commerce")')).toBeVisible();

    // Take Screenshot 1: Desktop Export Centre Presets
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_export_centre_presets.png'),
    });
  });

  test('2. Select Unreal Engine preset with Z-up, centimeters, FBX and ORM packing', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    await page.locator('[data-testid="open-export-centre-btn"]').click();
    const modal = page.locator('[data-testid="export-centre-modal"]');
    await expect(modal).toBeVisible();

    // Click Unreal Engine 5 preset
    await modal.locator('button:has-text("Unreal Engine 5")').click();

    // Verify FBX format is selected
    const fbxBtn = modal.locator('button:has-text(".FBX (Autodesk)")');
    await expect(fbxBtn).toBeVisible();

    // Verify ORM channel packing toggle is checked
    const ormCheckbox = modal.locator('input[type="checkbox"]').first();
    await expect(ormCheckbox).toBeChecked();

    // Take Screenshot 2: Desktop Export Unreal FBX with ORM
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_export_unreal_fbx_orm.png'),
    });
  });

  test('3. Select Web & LOD preset with LOD bundling and provenance report', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    await page.locator('[data-testid="open-export-centre-btn"]').click();
    const modal = page.locator('[data-testid="export-centre-modal"]');
    await expect(modal).toBeVisible();

    // Select Web & LOD preset
    await modal.locator('button:has-text("Web & E-Commerce")').click();

    // Verify Provenance summary box is visible
    await expect(modal.locator('text=Evidence Provenance Included in Package')).toBeVisible();
    await expect(modal.locator('text=provenance.json')).toBeVisible();

    // Trigger generate export
    const generateBtn = modal.locator('button:has-text("Generate Export Package (.ZIP)")');
    await expect(generateBtn).toBeVisible();
    await generateBtn.click();

    // Verify success banner appears
    await expect(modal.locator('text=Export Package Successfully Generated!')).toBeVisible({ timeout: 10000 });

    // Take Screenshot 3: Desktop Export LOD Bundle Manifest
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_export_lod_bundle_manifest.png'),
    });
  });

  test('4. Standalone WebGL Embed Viewer route loads and renders controls', async ({ page }) => {
    await page.goto('/embed/mock-astronaut');
    await page.waitForLoadState('networkidle');

    const embedViewer = page.locator('[data-testid="embed-webgl-viewer"]');
    await expect(embedViewer).toBeVisible();

    // Verify header branding and dimensions inside embed viewer
    await expect(embedViewer.locator('text=ObjectForge AI')).toBeVisible();
    await expect(embedViewer.locator('text=3D WebGL Viewer')).toBeVisible();

    // Verify bottom dock controls exist (Auto rotate, wireframe, AR view)
    await expect(embedViewer.locator('[data-testid="embed-auto-rotate-btn"]')).toBeVisible();
    await expect(embedViewer.locator('[data-testid="embed-wireframe-btn"]')).toBeVisible();
    await expect(embedViewer.locator('[data-testid="embed-ar-btn"]')).toBeVisible();

    // Take Screenshot 4: Standalone WebGL Embed Viewer
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_embed_webgl_viewer.png'),
    });
  });
});
