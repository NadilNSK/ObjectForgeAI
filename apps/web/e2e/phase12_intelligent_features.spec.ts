import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

test.describe('Phase 12 Advanced Intelligent Features UI', () => {
  const screenshotsDir = path.join(process.cwd(), 'artifacts', 'phase12', 'screenshots');

  test.beforeAll(() => {
    if (!fs.existsSync(screenshotsDir)) {
      fs.mkdirSync(screenshotsDir, { recursive: true });
    }
  });

  test('Physical traits audit badge and multi-object disambiguation modal', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    // Locate the Reconstruction Config Panel
    const configPanel = page.locator('[data-testid="reconstruction-config-panel"]');
    await expect(configPanel).toBeVisible({ timeout: 15000 });

    // Verify Physical Traits badge exists
    const traitsBadge = configPanel.locator('[data-testid="physical-traits-badge"]');
    await expect(traitsBadge).toBeVisible();

    // Verify Disambiguate Scene button exists
    const disambiguateBtn = configPanel.locator('[data-testid="open-disambiguation-btn"]');
    await expect(disambiguateBtn).toBeVisible();

    // Capture screenshot of config panel with physical traits alert
    await page.screenshot({
      path: path.join(screenshotsDir, 'desktop_physical_traits_alert.png'),
      fullPage: true,
    });

    // Open Multi-Object Disambiguation Modal
    await disambiguateBtn.click({ force: true });
    const modal = page.locator('[data-testid="multi-object-modal"]');
    await expect(modal).toBeVisible({ timeout: 8000 });

    // Capture screenshot of Multi-Object Disambiguation Modal
    await page.screenshot({
      path: path.join(screenshotsDir, 'desktop_multi_object_disambiguation.png'),
      fullPage: true,
    });

    // Close Modal
    const cancelBtn = page.locator('button:has-text("Cancel")');
    if (await cancelBtn.isVisible()) {
      await cancelBtn.click({ force: true });
    }
  });

  test('Surface Coverage Inspector and Material Correction Drawer in 3D Viewport', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    // Toggle Surface Coverage Inspector
    const coverageBtn = page.locator('[data-testid="toggle-coverage-btn"]');
    if (await coverageBtn.isVisible()) {
      await coverageBtn.click({ force: true });
      await page.waitForTimeout(500);

      // Capture screenshot of Surface Coverage Inspector
      await page.screenshot({
        path: path.join(screenshotsDir, 'desktop_surface_coverage_recapture.png'),
        fullPage: true,
      });

      // Toggle off
      await coverageBtn.click({ force: true });
    }

    // Toggle Material Correction Drawer
    const materialsBtn = page.locator('[data-testid="toggle-materials-btn"]');
    if (await materialsBtn.isVisible()) {
      await materialsBtn.click({ force: true });
      await page.waitForTimeout(500);

      // Capture screenshot of Material Correction Drawer
      await page.screenshot({
        path: path.join(screenshotsDir, 'desktop_material_correction_drawer.png'),
        fullPage: true,
      });

      // Toggle off
      await materialsBtn.click({ force: true });
    }
  });
});
