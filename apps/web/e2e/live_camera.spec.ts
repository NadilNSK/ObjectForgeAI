import { test, expect } from '@playwright/test';
import * as path from 'path';
import * as fs from 'fs';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '../../artifacts/phase06/screenshots');

test.describe('Phase 06 Intelligent Live Camera Capture E2E', () => {
  test.beforeAll(() => {
    if (!fs.existsSync(SCREENSHOT_DIR)) {
      fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    }
  });

  test('1. Desktop Edge: Full Interactive Viewfinder & Capture Workflow', async ({ page }, testInfo) => {
    // Run desktop workflow on Desktop Edge
    if (testInfo.project.name !== 'Desktop Edge') return;

    await page.goto('/');

    // Launch Live Camera modal via LeftPanel header action
    const liveCameraBtn = page.locator('button:has-text("Live Camera")');
    await expect(liveCameraBtn).toBeVisible({ timeout: 10000 });
    await liveCameraBtn.click();

    // Verify modal header & WebRTC live feed status
    await expect(page.locator('h2:has-text("Intelligent Live Camera Capture")')).toBeVisible({ timeout: 8000 });
    await expect(page.locator('text=WebRTC Direct')).toBeVisible();

    // Verify video stream element exists
    const video = page.locator('video');
    await expect(video).toBeAttached();

    // Verify Framing Reticle & Compass HUD
    await expect(page.locator('text=Keep Object Centered')).toBeVisible({ timeout: 8000 });
    await expect(page.locator('text=Orbital Progress')).toBeVisible();
    await expect(page.locator('text=/ 24 Recommended')).toBeVisible();

    // Capture viewfinder screenshot on Desktop Edge
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_live_camera_viewfinder.png'),
      fullPage: true,
    });

    // Verify shutter button is enabled once streaming
    const shutterBtn = page.locator('button[title="Capture Keyframe (Spacebar)"]');
    await expect(shutterBtn).toBeEnabled({ timeout: 8000 });

    // Capture keyframe snapshot #1
    await shutterBtn.click();
    await expect(page.locator('text=#1')).toBeVisible({ timeout: 5000 });

    // Capture keyframe snapshot #2
    await shutterBtn.click();
    await expect(page.locator('text=#2')).toBeVisible({ timeout: 5000 });
    await expect(page.locator('button:has-text("Submit (2)")')).toBeVisible();

    // Capture tray screenshot with keyframes populated
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_live_camera_keyframes_tray.png'),
      fullPage: true,
    });

    // Delete one keyframe to verify tray deletion / retake capability
    const deleteBtn = page.locator('button[title="Delete frame"]').first();
    await page.locator('img[alt="Keyframe 1"]').hover();
    if (await deleteBtn.isVisible()) {
      await deleteBtn.click();
      await expect(page.locator('button:has-text("Submit (1)")')).toBeVisible();
    }

    // Switch to Turntable Video recording mode
    const videoModeBtn = page.getByRole('button', { name: 'Turntable Video', exact: true });
    await expect(videoModeBtn).toBeVisible();
    await videoModeBtn.click();

    const recordBtn = page.locator('button:has-text("Record Turntable Sweep")');
    await expect(recordBtn).toBeVisible();
    await recordBtn.click();

    // Verify active recording state
    await expect(page.locator('button:has-text("Stop & Save")')).toBeVisible();
    await page.waitForTimeout(1100);

    const stopBtn = page.locator('button:has-text("Stop & Save")');
    await stopBtn.click();
    await expect(page.locator('button:has-text("Record Turntable Sweep")')).toBeVisible({ timeout: 5000 });

    // Cleanly close modal and verify hardware cleanup
    const closeBtn = page.locator('button[aria-label="Close live camera"]');
    await closeBtn.click();
    await expect(page.locator('h2:has-text("Intelligent Live Camera Capture")')).toHaveCount(0);

    const areTracksCleanedUp = await page.evaluate(() => {
      const videos = Array.from(document.querySelectorAll('video'));
      return videos.every((v) => {
        if (!v.srcObject) return true;
        const stream = v.srcObject as MediaStream;
        return stream.getTracks().every((t) => t.readyState === 'ended');
      });
    });
    expect(areTracksCleanedUp).toBe(true);
  });

  test('2. Camera Permission Denied / Error Fallback UI', async ({ browser }, testInfo) => {
    // Only capture permission fallback on Desktop Edge to avoid redundant screenshots
    if (testInfo.project.name !== 'Desktop Edge') return;

    const deniedContext = await browser.newContext({
      permissions: [],
    });
    const deniedPage = await deniedContext.newPage();

    await deniedPage.addInitScript(() => {
      if (navigator.mediaDevices) {
        navigator.mediaDevices.getUserMedia = () =>
          Promise.reject(new DOMException('Permission denied by user simulation', 'NotAllowedError'));
      }
    });

    await deniedPage.goto('/');

    const liveCameraBtn = deniedPage.locator('button:has-text("Live Camera")');
    await expect(liveCameraBtn).toBeVisible({ timeout: 10000 });
    await liveCameraBtn.click();

    // Verify Fallback UI renders gracefully
    await expect(
      deniedPage.locator('text=Camera Permission Required').or(deniedPage.locator('text=Starting Camera Stream...'))
    ).toBeVisible({ timeout: 6000 });
    await expect(deniedPage.locator('button:has-text("Retry Camera")')).toBeVisible();
    await expect(deniedPage.locator('button:has-text("Upload Files Instead")')).toBeVisible();

    await deniedPage.screenshot({
      path: path.join(SCREENSHOT_DIR, 'desktop_live_camera_permission_fallback.png'),
      fullPage: true,
    });

    await deniedContext.close();
  });

  test('3. Mobile Viewport Responsive Camera Experience', async ({ page }, testInfo) => {
    if (testInfo.project.name !== 'Mobile Edge') return;

    await page.goto('/');

    const liveCameraBtn = page.locator('button:has-text("Live Camera")');
    await expect(liveCameraBtn).toBeVisible({ timeout: 10000 });
    await liveCameraBtn.click();

    // Verify modal is open and mobile-friendly
    await expect(page.locator('h2:has-text("Intelligent Live Camera Capture")')).toBeVisible({ timeout: 8000 });
    await expect(page.locator('video')).toBeAttached();
    await expect(page.locator('text=Keep Object Centered')).toBeVisible({ timeout: 8000 });

    // Capture mobile view screenshot
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, 'mobile_live_camera_view.png'),
      fullPage: true,
    });

    // Close modal cleanly
    const closeBtn = page.locator('button[aria-label="Close live camera"]');
    await closeBtn.click();
    await expect(page.locator('h2:has-text("Intelligent Live Camera Capture")')).toHaveCount(0);
  });
});
