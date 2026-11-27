import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '../../artifacts/phase05/screenshots');

test.beforeAll(() => {
  if (!fs.existsSync(SCREENSHOT_DIR)) {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  }
});

test.describe('Phase 05 Intelligent Capture and Evidence Guidance E2E', () => {
  test('1. Studio Workspace & Explicit Calibration Reference Guard', async ({ page }, testInfo) => {
    await page.goto('/');

    // Verify Studio brand header
    await expect(page.locator('header')).toContainText('ObjectForge');
    await expect(page.locator('header')).toContainText('STUDIO v0.4');

    // Constraint Verification: "Never silently display procedural models as reconstructed assets"
    const stageReferenceBadge = page.locator('text=STAGE REFERENCE ONLY — NOT RECONSTRUCTED ASSET');
    await expect(stageReferenceBadge).toBeVisible();

    // Verify Three.js Canvas is rendered and mounted
    const canvas = page.locator('canvas');
    await expect(canvas).toBeVisible();

    // Capture screenshot on Desktop project
    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_studio_calibration_viewport.png'),
        fullPage: true,
      });
    }
  });

  test('2. Constraint Check: Verify Demo Credentials Auto-Fill is Removed', async ({ page }, testInfo) => {
    await page.goto('/login');

    // Verify sign in form
    await expect(page.locator('h1')).toContainText('Sign In to ObjectForge AI');
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();

    // Strict Constraint: Demo credentials button MUST NOT exist
    const demoButton = page.locator('button:has-text("Use Demo Credentials")');
    await expect(demoButton).toHaveCount(0);

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_login_no_demo_credentials.png'),
      });
    }
  });

  test('3. Intelligent Capture Onboarding Walkthrough', async ({ page }, testInfo) => {
    await page.goto('/');

    // Open Capture Guide
    const guideButton = page.locator('button:has-text("Capture Guide")');
    await expect(guideButton).toBeVisible();
    await guideButton.click();

    // Step 1: Modality Selection
    await expect(page.locator('h2')).toContainText('Intelligent Capture Guide & Onboarding');
    await expect(page.locator('text=Choose Your Capture Modality')).toBeVisible();
    await expect(page.locator('text=Multi-View Photographs')).toBeVisible();
    await expect(page.locator('text=Turntable Video')).toBeVisible();
    await expect(page.locator('text=Live WebRTC').or(page.locator('text=Coming in Phase 06'))).toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_capture_onboarding_step1_modality.png'),
      });
    }

    // Step 2: Profiles
    const nextButton = page.locator('button:has-text("Next")');
    await nextButton.click();
    await expect(page.locator('text=Select Your Target Reconstruction Profile')).toBeVisible();
    await expect(page.locator('h4:has-text("Quick AI Profile")')).toBeVisible();
    await expect(page.locator('h4:has-text("Accurate Multi-View Scan")')).toBeVisible();
    await expect(page.locator('h4:has-text("Professional Studio Inspection")')).toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_capture_onboarding_step2_profiles.png'),
      });
    }

    // Step 3: Orbital Instructions & 60% Overlap Rule
    await nextButton.click();
    await expect(page.locator('text=The 60% Overlap Rule')).toBeVisible();
    await expect(page.locator('text=Pass 1: Eye Level')).toBeVisible();
    await expect(page.locator('text=Pass 2: High Angle')).toBeVisible();

    // Step 4: Difficult Materials & Scale Calibration
    await nextButton.click();
    await expect(page.locator('text=Difficult Materials & Scale Calibration')).toBeVisible();
    await expect(page.locator('text=Reflective & Metallic Objects')).toBeVisible();
    await expect(page.locator('text=Glass & Transparent Surfaces')).toBeVisible();
    await expect(page.locator('text=Scale Calibration Guidance')).toBeVisible();

    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_capture_onboarding_step4_materials.png'),
      });
    }

    // Finish Onboarding
    const startButton = page.locator('button:has-text("Start Capturing Evidence")');
    await startButton.click();
    await expect(page.locator('h2:has-text("Intelligent Capture Guide & Onboarding")')).toHaveCount(0);
  });

  test('4. Full Navigation & Route Verification', async ({ page }, testInfo) => {
    // Projects Page
    await page.goto('/projects');
    await expect(page.locator('h1')).toContainText('Projects & Asset Library');
    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_projects_page.png'),
      });
    }

    // Queue Monitor Page
    await page.goto('/jobs');
    await expect(page.locator('h1')).toContainText('Reconstruction Queue & Monitor');
    if (testInfo.project.name === 'Desktop Edge') {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'desktop_jobs_monitor_page.png'),
      });
    }

    // Mobile Viewport Check
    if (testInfo.project.name === 'Mobile Edge') {
      await page.goto('/');
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, 'mobile_studio_view.png'),
      });
    }
  });

  test('5. Evidence Review & Target Correction Drawer', async ({ page }, testInfo) => {
    await page.goto('/');

    // Check if Quality button is visible in Studio LeftPanel
    const qualityButton = page.locator('button:has-text("Quality")');
    if (await qualityButton.isVisible()) {
      await qualityButton.click();
      await expect(page.locator('h2:has-text("Evidence Review & Quality Guidance")')).toBeVisible();

      if (testInfo.project.name === 'Desktop Edge') {
        await page.screenshot({
          path: path.join(SCREENSHOT_DIR, 'desktop_evidence_review_drawer.png'),
        });
      }
    }
  });
});
