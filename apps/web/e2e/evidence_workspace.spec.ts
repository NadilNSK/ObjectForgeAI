import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '../../artifacts/phase07/screenshots');

test.beforeAll(() => {
  if (!fs.existsSync(SCREENSHOT_DIR)) {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  }
});

test.describe('Phase 07 Intelligent Evidence Management Workspace E2E', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem('objectforge_token', 'mock_jwt_token_phase07');
    });

    // Mock projects API
    await page.route((url) => url.pathname === '/api/v1/projects', async (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'sandbox-session',
              name: 'Ceramic Mug Workspace Project',
              description: 'Phase 07 Evidence Workspace Evaluation',
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              user_id: 'mock-user-id',
            },
          ]),
        });
      }
      return route.continue();
    });

    // Mock cross-evidence consistency API
    await page.route((url) => url.pathname.includes('/evidence/consistency'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          total_items: 3,
          readiness_score: 88.5,
          readiness_status: 'ready_for_production_sfm',
          duplicates: [],
          target_consistency: {
            is_consistent: true,
            dominant_category: 'CERAMICS',
            consistency_pct: 100.0,
          },
          overlap_analysis: {
            mean_adjacent_overlap_pct: 68.2,
            meets_60_pct_rule: true,
          },
          grouping: {
            photos: 2,
            videos: 1,
            live_keyframes: 0,
          },
          recommendations: [
            'Evidence meets all physical photogrammetry and hybrid reconstruction criteria!',
            '1 image flagged as blurry. Retake or replace for sharper textures.',
          ],
        }),
      });
    });

    // Mock detailed metadata API
    await page.route((url) => url.pathname.endsWith('/metadata'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          evidence_id: 'ev-ceramic-001',
          project_id: 'sandbox-session',
          filename: 'ceramic_mug_001.jpg',
          file_type: 'image',
          file_size_bytes: 3450200,
          checksum_sha256: 'sha256_mock_001',
          download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300"><rect width="400" height="300" fill="%2318181b"/><circle cx="200" cy="150" r="80" fill="%237c3aed"/><text x="200" y="270" fill="white" font-size="16" text-anchor="middle">Ceramic Mug Orbit 01</text></svg>',
          metadata: { width: 3840, height: 2160 },
          exif: {
            Make: 'Sony',
            Model: 'ILCE-7RM4',
            FocalLengthIn35mmFilm: 35.0,
            FNumber: 4.0,
            ExposureTime: '1/125',
            ISO: 200,
          },
          camera_intrinsics: {
            fx_px: 3420.5,
            fy_px: 3420.5,
            cx_px: 1920.0,
            cy_px: 1080.0,
            fov_degrees: 58.6,
            source: 'exif_focal_35mm',
          },
          quality: {
            sharpness_laplacian_var: 214.5,
            mean_brightness: 0.52,
            shadow_clipping_ratio: 0.02,
            highlight_clipping_ratio: 0.01,
            perceptual_hash_dhash: 'f0e1d2c3b4a59687',
            needs_retake: false,
            retake_reasons: [],
          },
          user_target: {
            label: 'Ceramic Mug',
            category: 'CERAMICS',
            bbox: [0.15, 0.2, 0.85, 0.8],
            is_confirmed: true,
          },
        }),
      });
    });

    // Mock mask edit API
    await page.route((url) => url.pathname.includes('/mask/edit'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          evidence_id: 'ev-ceramic-001',
          mask_storage_path: 'projects/sandbox-session/masks/ev-ceramic-001_mask_edited.png',
          mask_download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect width="400" height="300" fill="%2306b6d4"/></svg>',
          action_applied: 'invert',
          message: "Mask successfully updated with 'invert' action",
        }),
      });
    });

    // Mock target update API
    await page.route((url) => url.pathname.endsWith('/target'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          evidence_id: 'ev-ceramic-001',
          primary_target: {
            label: 'Ceramic Coffee Mug',
            category: 'CERAMICS',
            confidence: 0.98,
            bbox: [0.15, 0.2, 0.85, 0.8],
          },
          detections: [],
          components: [],
          materials: { metallic: 0.05, ceramic: 0.95 },
        }),
      });
    });

    // Mock generic evidence list API
    await page.route((url) => url.pathname.endsWith('/evidence') || url.pathname.endsWith('/evidence/'), async (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'ev-ceramic-001',
              project_id: 'sandbox-session',
              filename: 'ceramic_mug_001.jpg',
              file_name: 'ceramic_mug_001.jpg',
              file_type: 'image',
              file_size_bytes: 3450200,
              file_size: 3450200,
              storage_path: 'projects/sandbox-session/evidence/ceramic_mug_001.jpg',
              download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300"><rect width="400" height="300" fill="%2318181b"/><circle cx="200" cy="150" r="80" fill="%237c3aed"/><text x="200" y="270" fill="white" font-size="16" text-anchor="middle">Ceramic Mug Orbit 01</text></svg>',
              checksum_sha256: 'sha256_mock_001',
              metadata_json: {
                width: 3840,
                height: 2160,
                megapixels: 8.29,
                quality: {
                  sharpness_laplacian: 214.5,
                  sharpness_laplacian_var: 214.5,
                  is_sharp: true,
                  mean_brightness: 0.52,
                  shadow_clipping_ratio: 0.02,
                  highlight_clipping_ratio: 0.01,
                  perceptual_hash_dhash: 'f0e1d2c3b4a59687',
                  needs_retake: false,
                  retake_reasons: [],
                },
                camera_intrinsics: {
                  fx: 3420.5,
                  fy: 3420.5,
                  cx: 1920.0,
                  cy: 1080.0,
                  fx_px: 3420.5,
                  fy_px: 3420.5,
                  cx_px: 1920.0,
                  cy_px: 1080.0,
                  fov_degrees: 58.6,
                  intrinsic_source: 'exif_focal_35mm',
                },
                exif: {
                  Make: 'Sony',
                  Model: 'ILCE-7RM4',
                  FocalLengthIn35mmFilm: 35.0,
                  FNumber: 4.0,
                  ExposureTime: '1/125',
                  ISO: 200,
                },
                user_target: {
                  label: 'Ceramic Mug',
                  category: 'CERAMICS',
                  bbox: [0.15, 0.2, 0.85, 0.8],
                  is_confirmed: true,
                },
              },
              created_at: new Date().toISOString(),
            },
            {
              id: 'ev-ceramic-002',
              project_id: 'sandbox-session',
              filename: 'ceramic_mug_002_blur.jpg',
              file_name: 'ceramic_mug_002_blur.jpg',
              file_type: 'image',
              file_size_bytes: 2980100,
              file_size: 2980100,
              storage_path: 'projects/sandbox-session/evidence/ceramic_mug_002_blur.jpg',
              download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300"><rect width="400" height="300" fill="%2318181b"/><circle cx="200" cy="150" r="80" fill="%23f59e0b"/><text x="200" y="270" fill="white" font-size="16" text-anchor="middle">Ceramic Mug Orbit 02 (Blurry)</text></svg>',
              checksum_sha256: 'sha256_mock_002',
              metadata_json: {
                width: 3840,
                height: 2160,
                megapixels: 8.29,
                quality: {
                  sharpness_laplacian: 42.1,
                  sharpness_laplacian_var: 42.1,
                  is_sharp: false,
                  mean_brightness: 0.48,
                  shadow_clipping_ratio: 0.04,
                  highlight_clipping_ratio: 0.02,
                  perceptual_hash_dhash: 'f0e1d2c3b4a59688',
                  needs_retake: true,
                  retake_reasons: ['Image is blurry (Laplacian variance 42.1 < 60.0)'],
                },
                camera_intrinsics: {
                  fx: 3420.5,
                  fy: 3420.5,
                  cx: 1920.0,
                  cy: 1080.0,
                  fx_px: 3420.5,
                  fy_px: 3420.5,
                  cx_px: 1920.0,
                  cy_px: 1080.0,
                  fov_degrees: 58.6,
                  intrinsic_source: 'exif_focal_35mm',
                },
                exif: {
                  Make: 'Sony',
                  Model: 'ILCE-7RM4',
                  FocalLengthIn35mmFilm: 35.0,
                  FNumber: 4.0,
                  ExposureTime: '1/30',
                  ISO: 400,
                },
              },
              created_at: new Date(Date.now() - 60000).toISOString(),
            },
            {
              id: 'ev-turntable-video',
              project_id: 'sandbox-session',
              filename: 'turntable_capture.mp4',
              file_name: 'turntable_capture.mp4',
              file_type: 'video',
              file_size_bytes: 18450000,
              file_size: 18450000,
              storage_path: 'projects/sandbox-session/evidence/turntable_capture.mp4',
              download_url: '',
              checksum_sha256: 'sha256_mock_video',
              metadata_json: {
                width: 1920,
                height: 1080,
                duration_seconds: 14.5,
                fps: 30.0,
                frame_count: 435,
                codec: 'H264',
                quality: {
                  sharpness_laplacian_var: 168.0,
                  is_sharp: true,
                  mean_brightness: 0.55,
                  needs_retake: false,
                },
              },
              created_at: new Date(Date.now() - 120000).toISOString(),
            },
          ]),
        });
      }
      return route.continue();
    });
  });

  test('1. Studio Workspace Launch & Evidence Workspace Modal', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;

    await page.goto('/');

    // Switch to Evidence tab in LeftPanel
    const evidenceTabButton = page.locator('button:has-text("Evidence")');
    await expect(evidenceTabButton).toBeVisible({ timeout: 10000 });
    await evidenceTabButton.click();

    // Verify Open Evidence Workspace button
    const workspaceButton = page.locator('button:has-text("Open Evidence Workspace")');
    await expect(workspaceButton).toBeVisible({ timeout: 8000 });
    await workspaceButton.click();

    // Verify Evidence Management Workspace opened
    await expect(page.getByRole('heading', { name: 'Evidence Management Workspace' })).toBeVisible({ timeout: 8000 });

    // Verify Consistency Bar metrics
    await expect(page.locator('text=Reconstruction Readiness:')).toBeVisible();
    await expect(page.locator('text=Sequential Overlap:')).toBeVisible();
    await expect(page.locator('text=68.2%')).toBeVisible();
    await expect(page.locator('text=Target Class:')).toBeVisible();

    // Verify Thumbnail Grid shows items
    await expect(page.locator('text=ceramic_mug_001.jpg').first()).toBeVisible();
    await expect(page.locator('text=ceramic_mug_002_blur.jpg').first()).toBeVisible();
    await expect(page.locator('text=RETAKE').first()).toBeVisible();

    // Capture Screenshot 1
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_evidence_workspace_grid.png'),
    });
  });

  test('2. Deep Zoom & Pan Inspection Drawer with EXIF & Camera Intrinsics', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;

    await page.goto('/');

    // Open Evidence Tab
    await page.locator('button:has-text("Evidence")').click();

    // Click on Inspect Target & Quality directly on the first evidence item in LeftPanel
    const inspectBtn = page.locator('button[title="Inspect Target & Quality"]').first();
    await expect(inspectBtn).toBeVisible({ timeout: 8000 });
    await inspectBtn.click();

    // Verify Inspection Modal is open
    const modal = page.locator('[data-testid="evidence-inspection-modal"]');
    await expect(modal).toBeVisible({ timeout: 8000 });
    await expect(modal.locator('h2:has-text("ceramic_mug_001.jpg")')).toBeVisible();

    // Check Zoom Controls are present inside modal
    await expect(modal.locator('button[title*="Zoom In"]')).toBeVisible();
    await expect(modal.locator('button[title*="Zoom Out"]')).toBeVisible();
    await expect(modal.locator('button[title*="Reset View"]')).toBeVisible();

    // Check Quality Tab contents
    await expect(modal.locator('text=Photometric Quality Diagnostics')).toBeVisible();
    await expect(modal.locator('text=214.5 σ²')).toBeVisible();

    // Switch to Camera Tab
    await modal.locator('button[data-tab="camera"]').click();
    await expect(modal.locator('text=Camera & EXIF Metadata')).toBeVisible();
    await expect(modal.locator('text=Sony ILCE-7RM4')).toBeVisible();
    await expect(modal.locator('text=35 mm')).toBeVisible();
    await expect(modal.locator('text=58.6°')).toBeVisible();

    // Capture Screenshot 2
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_evidence_inspection_drawer.png'),
    });
  });

  test('3. Interactive Target Correction & Segmentation Mask Refinement', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;

    await page.goto('/');

    // Open Evidence Tab -> Inspect first item
    await page.locator('button:has-text("Evidence")').click();
    const inspectBtn = page.locator('button[title="Inspect Target & Quality"]').first();
    await inspectBtn.click();

    const modal = page.locator('[data-testid="evidence-inspection-modal"]');
    await expect(modal).toBeVisible();

    // Switch to Target Tab
    await modal.locator('button[data-tab="target"]').click();
    await expect(modal.locator('text=Target Object Localization')).toBeVisible();
    const labelInput = modal.locator('input[placeholder*="Ceramic Mug"]');
    await expect(labelInput).toBeVisible();

    // Switch to Mask Tab
    await modal.locator('button[data-tab="mask"]').click();
    await expect(modal.locator('text=Interactive Mask Refinement')).toBeVisible();

    // Verify morphological operation buttons
    const invertButton = modal.locator('button:has-text("Invert Mask")');
    await expect(invertButton).toBeVisible();
    await invertButton.click();

    // Verify feedback message
    await expect(modal.locator('text=Mask successfully updated')).toBeVisible();

    // Capture Screenshot 3
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_evidence_mask_editor.png'),
    });
  });

  test('4. Cross-Evidence Readiness Recommendations & Filtering', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Desktop Edge') return;

    await page.goto('/');

    // Open Evidence Tab -> Workspace
    await page.locator('button:has-text("Evidence")').click();
    await page.locator('button:has-text("Open Evidence Workspace")').click();

    await expect(page.getByRole('heading', { name: 'Evidence Management Workspace' })).toBeVisible();

    // Expand Readiness Tips
    const tipsButton = page.locator('button:has-text("Readiness Tips")');
    await expect(tipsButton).toBeVisible();
    await tipsButton.click();

    // Verify recommendations
    await expect(page.locator('text=Evidence meets all physical photogrammetry and hybrid reconstruction criteria!')).toBeVisible();

    // Test Quality filter: Retake Flag
    const retakeFilter = page.locator('button:has-text("Retake Flag")');
    await expect(retakeFilter).toBeVisible();
    await retakeFilter.click();

    // Only the blurry item should be visible now in the workspace gallery
    await expect(page.locator('text=ceramic_mug_002_blur.jpg').first()).toBeVisible();

    // Capture Screenshot 4
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_cross_evidence_readiness.png'),
    });
  });
});
