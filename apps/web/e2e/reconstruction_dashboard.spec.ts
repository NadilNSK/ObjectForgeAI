import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '../../artifacts/phase08/screenshots');

test.describe('Phase 08 Reconstruction Configuration & Job Management Dashboard', () => {
  test.beforeAll(() => {
    if (!fs.existsSync(SCREENSHOT_DIR)) {
      fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    }
  });

  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem('objectforge_token', 'mock_jwt_token_phase08');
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
              name: 'Industrial Valve Digital Twin',
              description: 'Phase 08 High-Precision 3D Reconstruction',
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              user_id: 'mock-user-id',
            },
          ]),
        });
      }
      return route.continue();
    });

    // Mock hardware capabilities & profiles
    await page.route((url) => url.pathname === '/api/v1/reconstruction/profiles', async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          compute_device: 'cuda',
          cuda_available: true,
          vram_mb: 8192.0,
          cpu_cores: 16,
          ram_gb: 32.0,
          supported_modes: ['single_image', 'photogrammetry', 'video', 'hybrid', 'optimized_asset'],
          profiles: [
            { name: 'FAST_LOW_VRAM', description: 'Fast preview mesh', recommended_for: 'Turntables', vram_budget_mb: 3500 },
            { name: 'BALANCED', description: 'Standard high-fidelity scan', recommended_for: 'Multi-view photos', vram_budget_mb: 6000 },
            { name: 'HIGH_QUALITY', description: 'Ultra-dense Poisson mesh', recommended_for: 'Production twins', vram_budget_mb: 12000 },
            { name: 'CPU_FALLBACK', description: 'Pure CPU chunked processing', recommended_for: 'CI/CD servers', vram_budget_mb: 0 },
          ],
        }),
      });
    });

    // Mock evidence list
    await page.route((url) => url.pathname.includes('/api/v1/') && url.pathname.includes('/evidence') && !url.pathname.includes('/consistency'), async (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'ev-001',
              project_id: 'sandbox-session',
              filename: 'valve_orbit_001.jpg',
              file_type: 'image',
              file_size_bytes: 4210000,
              checksum: 'mock_checksum_1',
              download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect fill="%2327272a" width="100" height="100"/></svg>',
              created_at: new Date().toISOString(),
            },
            {
              id: 'ev-002',
              project_id: 'sandbox-session',
              filename: 'valve_orbit_002.jpg',
              file_type: 'image',
              file_size_bytes: 4190000,
              checksum: 'mock_checksum_2',
              download_url: 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect fill="%2327272a" width="100" height="100"/></svg>',
              created_at: new Date().toISOString(),
            },
          ]),
        });
      }
      return route.continue();
    });

    // Mock job estimation
    await page.route((url) => url.pathname.includes('/api/v1/') && url.pathname.includes('/jobs/estimate'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          mode: 'photogrammetry',
          estimated_duration_seconds: 48,
          estimated_seconds: 48,
          estimated_ram_mb: 2448,
          estimated_vram_mb: 2500,
          estimated_vram_gb: 2.5,
          recommended_profile: 'BALANCED',
          recommended_hardware: 'CUDA GPU (8 GB VRAM)',
          consent_required: false,
        }),
      });
    });

    // Mock jobs list (API only!)
    await page.route((url) => url.pathname.includes('/api/v1/') && url.pathname.endsWith('/jobs'), async (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'job-recon-active-001',
              project_id: 'sandbox-session',
              mode: 'photogrammetry',
              engine_mode: 'photogrammetry',
              quality_profile: 'high',
              status: 'RUNNING',
              current_stage: 'dense_surface_reconstruction',
              display_stage: 'Multi-View Dense MVS Depth',
              stage_index: 4,
              total_stages: 7,
              progress_percent: 58.5,
              progress_pct: 58.5,
              evidence_count: 24,
              created_at: new Date(Date.now() - 32000).toISOString(),
              telemetry_json: { celery_task_id: 'celery-task-uuid-8874' },
              config_json: {
                quality_profile: 'high',
                parameters: { dense_mesher: 'Poisson', uv_resolution: '2048' },
              },
            },
            {
              id: 'job-recon-comp-002',
              project_id: 'sandbox-session',
              mode: 'hybrid',
              engine_mode: 'hybrid',
              quality_profile: 'balanced',
              status: 'COMPLETED',
              current_stage: 'asset_packaging_and_storage',
              display_stage: 'Reconstruction Complete',
              stage_index: 7,
              total_stages: 7,
              progress_percent: 100.0,
              progress_pct: 100.0,
              evidence_count: 16,
              created_at: new Date(Date.now() - 120000).toISOString(),
              telemetry_json: { celery_task_id: 'celery-task-uuid-6651' },
              config_json: {
                quality_profile: 'balanced',
                parameters: { dense_mesher: 'Poisson', uv_resolution: '2048' },
              },
            },
            {
              id: 'job-recon-failed-003',
              project_id: 'sandbox-session',
              mode: 'single_image',
              engine_mode: 'single_image',
              quality_profile: 'fast',
              status: 'FAILED',
              current_stage: 'neural_surface_inference',
              display_stage: 'Neural Surface Inference',
              stage_index: 2,
              total_stages: 7,
              progress_percent: 25.0,
              progress_pct: 25.0,
              evidence_count: 1,
              error_message: 'CUDA Out-Of-Memory during multi-scale volume rasterization. Retry with CPU fallback.',
              created_at: new Date(Date.now() - 240000).toISOString(),
              telemetry_json: { celery_task_id: 'celery-task-uuid-2231' },
              config_json: {
                quality_profile: 'fast',
                retry_of_job_id: null,
              },
            },
          ]),
        });
      }
      return route.continue();
    });

    // Mock cancel job
    await page.route((url) => url.pathname.includes('/api/v1/') && url.pathname.includes('/cancel'), async (route) => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          job_id: 'job-recon-active-001',
          project_id: 'sandbox-session',
          status: 'cancelled',
          message: 'Reconstruction job was successfully cancelled',
        }),
      });
    });

    // Mock retry job
    await page.route((url) => url.pathname.includes('/api/v1/') && url.pathname.includes('/retry'), async (route) => {
      return route.fulfill({
        status: 202,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'job-recon-retried-004',
          project_id: 'sandbox-session',
          mode: 'single_image',
          engine_mode: 'single_image',
          quality_profile: 'fast',
          status: 'PENDING',
          current_stage: 'queued',
          display_stage: 'Evidence Preparation',
          stage_index: 1,
          total_stages: 7,
          progress_percent: 0.0,
          progress_pct: 0.0,
          created_at: new Date().toISOString(),
          config_json: {
            retry_of_job_id: 'job-recon-failed-003',
            quality_profile: 'fast',
          },
        }),
      });
    });
  });

  test('01. Reconstruction Config Panel: Mode selection, quality profiles & hybrid consent', async ({ page }, testInfo) => {
    await page.goto('/');

    const configPanel = page.locator('[data-testid="reconstruction-config-panel"]');
    await expect(configPanel).toBeVisible({ timeout: 10000 });

    // Verify hardware banner
    await expect(page.locator('text=CUDA GPU')).toBeVisible();

    // Verify engine modes with precise locators
    const photoBtn = configPanel.locator('button:has(span:text-is("Photogrammetry"))');
    const hybridBtn = configPanel.locator('button:has(span:text-is("Hybrid AI"))');
    const videoBtn = configPanel.locator('button:has(span:text-is("Video to 3D"))');
    const singleBtn = configPanel.locator('button:has(span:text-is("Single Image"))');

    await expect(photoBtn).toBeVisible();
    await expect(hybridBtn).toBeVisible();
    await expect(videoBtn).toBeVisible();
    await expect(singleBtn).toBeVisible();

    // Switch to Hybrid AI mode and verify consent gate appears
    await hybridBtn.click();
    await expect(page.locator('text=Hybrid Generative Geometry Consent')).toBeVisible();
    await expect(page.locator('text=I consent to approximate AI geometry completion')).toBeVisible();

    // Toggle advanced settings accordion
    await page.click('button:has-text("Advanced Reconstruction Parameters")');
    await expect(page.locator('text=Feature Matcher')).toBeVisible();
    await expect(page.getByRole('button', { name: 'SIFT', exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: 'ORB', exact: true })).toBeVisible();
    await expect(page.locator('text=Dense Reconstruction')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Poisson', exact: true })).toBeVisible();

    // Switch quality preset to ULTRA
    await page.click('button:has-text("ULTRA")');

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_reconstruction_config_panel.png'),
        fullPage: false,
      });
    }
  });

  test('02. Right Inspector: Viewport telemetry, 3D transforms & provenance distribution', async ({ page }, testInfo) => {
    await page.goto('/');

    const inspector = page.locator('[data-testid="right-inspector"]');
    await expect(inspector).toBeVisible({ timeout: 10000 });

    // Verify 3D Transforms inputs
    await expect(inspector.locator('text=Transform')).toBeVisible();
    await expect(inspector.locator('text=Position (X, Y, Z)')).toBeVisible();
    await expect(inspector.locator('text=Rotation (° X, Y, Z)')).toBeVisible();
    await expect(inspector.locator('text=Uniform Scale')).toBeVisible();

    // Verify Dimension & Mesh Telemetry
    await expect(inspector.locator('text=Dimension & Mesh Telemetry')).toBeVisible();
    await expect(inspector.locator('text=Polygons')).toBeVisible();
    await expect(inspector.locator('text=Vertices')).toBeVisible();

    // Switch to Provenance tab inside the inspector
    await inspector.locator('button:has-text("Provenance")').click();
    await expect(inspector.locator('text=Surface Provenance')).toBeVisible();
    await expect(inspector.locator('text=Observed Geometry')).toBeVisible();
    await expect(inspector.locator('text=AI Estimated Geometry')).toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_right_inspector_telemetry.png'),
        fullPage: false,
      });
    }
  });

  test('03. Jobs Dashboard: 7-stage pipeline stepper & live progress observability', async ({ page }, testInfo) => {
    await page.goto('/jobs');

    const dashboard = page.locator('[data-testid="jobs-dashboard"]');
    await expect(dashboard).toBeVisible({ timeout: 10000 });

    // Verify metric cards
    await expect(page.locator('text=Active Pipelines')).toBeVisible();
    await expect(page.locator('text=Completed Assets')).toBeVisible();
    await expect(page.locator('text=Total Submissions')).toBeVisible();

    // Verify active job card
    const activeCard = page.locator('[data-testid="job-card-job-recon-active-001"]');
    await expect(activeCard).toBeVisible();

    // Verify 7 stages in stepper
    await expect(activeCard.locator('span[title="Evidence Prep"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Feature Match"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Sparse SfM"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Dense MVS"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Mesh Surface"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Texture & PBR"]')).toBeVisible();
    await expect(activeCard.locator('span[title="Packaging"]')).toBeVisible();

    // Check progress percentage and stage
    await expect(activeCard.locator('text=58.5%')).toBeVisible();
    await expect(activeCard.locator('text=Multi-View Dense MVS Depth')).toBeVisible();

    // Open telemetry logs drawer
    await activeCard.locator('button:has-text("Telemetry Logs")').click();
    await expect(activeCard.locator('text=celery-task-uuid-8874')).toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_jobs_dashboard_stepper.png'),
        fullPage: false,
      });
    }
  });

  test('04. Jobs Filtering, Lifecycle Actions & Retry Flow', async ({ page }, testInfo) => {
    await page.goto('/jobs');

    // Filter by FAILED status
    await page.click('button:has-text("Failed")');
    const failedCard = page.locator('[data-testid="job-card-job-recon-failed-003"]');
    await expect(failedCard).toBeVisible();

    // Verify error diagnostics
    await failedCard.locator('button:has-text("Telemetry Logs")').click();
    await expect(failedCard.locator('text=CUDA Out-Of-Memory')).toBeVisible();

    // Click Retry button
    await failedCard.locator('button:has-text("Retry")').click();

    // Filter by ALL
    await page.click('button:has-text("All Jobs")');

    // Test Search input
    await page.fill('input[placeholder*="Search by Job ID"]', 'recon-active');
    await expect(page.locator('[data-testid="job-card-job-recon-active-001"]')).toBeVisible();
    await expect(page.locator('[data-testid="job-card-job-recon-comp-002"]')).not.toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_jobs_filtering_actions.png'),
        fullPage: false,
      });
    }
  });
});
