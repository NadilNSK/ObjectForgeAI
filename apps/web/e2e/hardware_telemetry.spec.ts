import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

test.describe('Phase 11 Hardware Telemetry and Queue Routing UI', () => {
  const screenshotsDir = path.join(process.cwd(), 'artifacts', 'phase11', 'screenshots');

  test.beforeAll(() => {
    if (!fs.existsSync(screenshotsDir)) {
      fs.mkdirSync(screenshotsDir, { recursive: true });
    }
  });

  test('Hardware telemetry strip and device preference routing in Studio Config Panel', async ({ page }) => {
    // Navigate to studio home
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    // Locate the Reconstruction Config Panel
    const configPanel = page.locator('[data-testid="reconstruction-config-panel"]');
    await expect(configPanel).toBeVisible({ timeout: 15000 });

    // Verify Hardware status exists (either GPU READY or CPU FALLBACK)
    const hardwareBadge = configPanel.locator('text=/GPU READY|CPU FALLBACK|ACCELERATED/');
    await expect(hardwareBadge.first()).toBeVisible();

    // Verify Worker Queues telemetry is displayed
    const queueInfo = configPanel.locator('text=gpu_queue');
    await expect(queueInfo.first()).toBeVisible();

    // Verify Device Preference Buttons (Auto, GPU Queue, CPU Queue)
    const autoBtn = configPanel.locator('button:has-text("Auto (Recommended)")');
    const gpuBtn = configPanel.locator('button:has-text("GPU Queue")');
    const cpuBtn = configPanel.locator('button:has-text("CPU Queue")');

    await expect(autoBtn).toBeVisible();
    await expect(gpuBtn).toBeVisible();
    await expect(cpuBtn).toBeVisible();

    // Click GPU Queue preference
    await gpuBtn.click();
    await expect(configPanel.locator('text=GPU Queue (CUDA)')).toBeVisible();

    // Capture screenshot of config panel with telemetry
    await page.screenshot({
      path: path.join(screenshotsDir, 'desktop_hardware_telemetry_vram.png'),
      fullPage: true,
    });

    // Click CPU Queue preference
    await cpuBtn.click();
    await expect(configPanel.locator('text=CPU Queue (Safe)')).toBeVisible();

    // Capture screenshot of queue routing
    await page.screenshot({
      path: path.join(screenshotsDir, 'desktop_queue_routing_config.png'),
      fullPage: true,
    });
  });

  test('Reconstruction Jobs dashboard displays queue observability', async ({ page }) => {
    await page.goto('/jobs');
    await page.waitForLoadState('networkidle');

    const jobsDashboard = page.locator('[data-testid="jobs-dashboard"]');
    await expect(jobsDashboard).toBeVisible({ timeout: 15000 });

    // Header & Queue title
    await expect(page.locator('text=Reconstruction Queue & Monitor')).toBeVisible();

    // Capture screenshot of jobs queue dashboard
    await page.screenshot({
      path: path.join(screenshotsDir, 'desktop_job_device_indicators.png'),
      fullPage: true,
    });
  });
});
