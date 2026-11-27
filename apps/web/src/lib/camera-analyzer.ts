/**
 * src/lib/camera-analyzer.ts
 *
 * Lightweight client-side computer vision routines executing in real-time
 * on HTML5 canvas buffers:
 * - 3x3 Discrete Laplacian kernel variance for motion/defocus blur assessment
 * - Luminance histogram and shadow/highlight clipping exposure metrics
 * - Inter-frame Mean Absolute Difference (MAD) for camera shake/speed warning
 * - Difference Hashing (dHash) for duplicate frame detection & keyframe selection
 */

export interface FrameQualityMetrics {
  sharpness: number;
  isSharp: boolean;
  exposure: number;
  exposureStatus: 'optimal' | 'underexposed' | 'overexposed';
  motionDifference: number;
  isMovingTooFast: boolean;
  dHash: string;
}

export function analyzeCanvasFrame(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  previousGrayBuffer: Uint8ClampedArray | null
): {
  metrics: FrameQualityMetrics;
  currentGrayBuffer: Uint8ClampedArray;
} {
  // Subsample to 160x120 for fast 60fps / 30fps evaluation without blocking UI
  const targetW = 160;
  const targetH = 120;

  // Offscreen canvas for fast downscaled analysis
  const offCanvas = document.createElement('canvas');
  offCanvas.width = targetW;
  offCanvas.height = targetH;
  const offCtx = offCanvas.getContext('2d', { willReadFrequently: true });

  if (!offCtx) {
    const dummyGray = new Uint8ClampedArray(targetW * targetH);
    return {
      metrics: {
        sharpness: 35.0,
        isSharp: true,
        exposure: 0.5,
        exposureStatus: 'optimal',
        motionDifference: 0.0,
        isMovingTooFast: false,
        dHash: '0000000000000000',
      },
      currentGrayBuffer: dummyGray,
    };
  }

  // Draw current frame into downscaled buffer
  offCtx.drawImage(ctx.canvas, 0, 0, width, height, 0, 0, targetW, targetH);
  const imgData = offCtx.getImageData(0, 0, targetW, targetH);
  const data = imgData.data;

  // 1. Grayscale Conversion & Exposure calculation
  const totalPixels = targetW * targetH;
  const gray = new Uint8ClampedArray(totalPixels);
  let luminanceSum = 0;
  let shadowClipped = 0;
  let highlightClipped = 0;

  for (let i = 0; i < totalPixels; i++) {
    const r = data[i * 4];
    const g = data[i * 4 + 1];
    const b = data[i * 4 + 2];
    // ITU-R BT.601 standard luminance coefficients
    const y = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
    gray[i] = y;
    luminanceSum += y;

    if (y < 20) shadowClipped++;
    else if (y > 235) highlightClipped++;
  }

  const meanLuminance = luminanceSum / (totalPixels * 255.0);
  let exposureStatus: 'optimal' | 'underexposed' | 'overexposed' = 'optimal';
  if (meanLuminance < 0.22 || shadowClipped / totalPixels > 0.45) {
    exposureStatus = 'underexposed';
  } else if (meanLuminance > 0.78 || highlightClipped / totalPixels > 0.35) {
    exposureStatus = 'overexposed';
  }

  // 2. Discrete Laplacian 3x3 Convolution for Focus / Sharpness
  // Kernel:
  // [ 0,  1,  0 ]
  // [ 1, -4,  1 ]
  // [ 0,  1,  0 ]
  let laplacianSum = 0;
  let laplacianSqSum = 0;
  let kernelCount = 0;

  for (let y = 1; y < targetH - 1; y++) {
    const rowOffset = y * targetW;
    const rowAbove = (y - 1) * targetW;
    const rowBelow = (y + 1) * targetW;

    for (let x = 1; x < targetW - 1; x++) {
      const center = gray[rowOffset + x];
      const top = gray[rowAbove + x];
      const bottom = gray[rowBelow + x];
      const left = gray[rowOffset + x - 1];
      const right = gray[rowOffset + x + 1];

      const lap = top + bottom + left + right - 4 * center;
      laplacianSum += lap;
      laplacianSqSum += lap * lap;
      kernelCount++;
    }
  }

  const meanLap = laplacianSum / kernelCount;
  const varianceLap = Math.max(0, laplacianSqSum / kernelCount - meanLap * meanLap);
  const sharpness = parseFloat(varianceLap.toFixed(1));
  const isSharp = sharpness >= 20.0; // Sharpness threshold

  // 3. Temporal Motion / Camera Speed (Inter-frame difference)
  let motionDifference = 0;
  if (previousGrayBuffer && previousGrayBuffer.length === gray.length) {
    let diffSum = 0;
    for (let i = 0; i < totalPixels; i++) {
      diffSum += Math.abs(gray[i] - previousGrayBuffer[i]);
    }
    motionDifference = parseFloat((diffSum / (totalPixels * 255.0)).toFixed(3));
  }
  const isMovingTooFast = motionDifference > 0.12;

  // 4. Perceptual Difference Hash (dHash) for Duplicate Detection (8x8)
  const dHash = computeDHash(gray, targetW, targetH);

  return {
    metrics: {
      sharpness,
      isSharp,
      exposure: parseFloat(meanLuminance.toFixed(2)),
      exposureStatus,
      motionDifference,
      isMovingTooFast,
      dHash,
    },
    currentGrayBuffer: gray,
  };
}

/**
 * 64-bit gradient difference hash (dHash) computed on subsampled 9x8 grid.
 */
function computeDHash(gray: Uint8ClampedArray, width: number, height: number): string {
  // Sample 9 horizontal points across 8 vertical rows
  let hashBits = '';
  const stepX = Math.floor(width / 10);
  const stepY = Math.floor(height / 9);

  for (let y = 1; y <= 8; y++) {
    const rowIdx = y * stepY * width;
    for (let x = 1; x <= 8; x++) {
      const leftPixel = gray[rowIdx + x * stepX];
      const rightPixel = gray[rowIdx + (x + 1) * stepX];
      hashBits += leftPixel > rightPixel ? '1' : '0';
    }
  }

  // Convert 64 bits to 16 hex chars
  let hexString = '';
  for (let i = 0; i < hashBits.length; i += 4) {
    const nibble = hashBits.substring(i, i + 4);
    hexString += parseInt(nibble, 2).toString(16);
  }
  return hexString;
}

/**
 * Calculates Hamming distance between two 64-bit hex dHashes.
 * Distance < 6 indicates near-identical or duplicate frame.
 */
export function calculateHammingDistance(hashA: string, hashB: string): number {
  if (hashA.length !== hashB.length) return 64;
  let distance = 0;
  for (let i = 0; i < hashA.length; i++) {
    const valA = parseInt(hashA[i], 16);
    const valB = parseInt(hashB[i], 16);
    let xor = valA ^ valB;
    while (xor > 0) {
      distance += xor & 1;
      xor >>= 1;
    }
  }
  return distance;
}
