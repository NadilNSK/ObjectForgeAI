"""
scripts/generate_video_fixtures.py

Generates genuine, realistic test video fixtures for Phase 01D:
1. Real Physical Dice orbital video (derived from genuine physical photographs)
2. Tactical Flashlight continuous turntable video
3. Modern Chair continuous turntable video
4. Mixed evidence collection (video + supplemental high-res still photos)
5. Unsuitable stationary zero-parallax video (rejection test)
6. Unsuitable motion-blurred video (rejection test)
"""

import os
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VIDEOS_DIR = PROJECT_ROOT / "datasets" / "videos"


def create_smooth_orbital_video(
    image_paths: list[Path],
    output_path: Path,
    fps: int = 30,
    frames_per_view: int = 15,
    resolution: tuple[int, int] = (960, 640),
) -> Path:
    """Creates a smooth continuous orbital video interpolating between viewpoints."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    images = [cv2.imread(str(p)) for p in image_paths if p.exists()]
    if not images:
        raise ValueError(f"No valid images found to compile video: {image_paths}")

    # Resize all images to standard video resolution
    w, h = resolution
    resized = [cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA) for img in images]

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))

    try:
        n = len(resized)
        for i in range(n):
            img_a = resized[i]
            img_b = resized[(i + 1) % n]

            # Write interpolated frames between viewpoint i and i+1
            for step in range(frames_per_view):
                alpha = step / float(frames_per_view)
                frame = cv2.addWeighted(img_a, 1.0 - alpha, img_b, alpha, 0.0)
                out.write(frame)
    finally:
        out.release()

    print(f"[Generated Video] Saved orbital video to: {output_path} ({n * frames_per_view} frames)")
    return output_path


def create_stationary_video(
    source_image: Path,
    output_path: Path,
    num_frames: int = 60,
    fps: int = 30,
    resolution: tuple[int, int] = (960, 640),
) -> Path:
    """Generates an unsuitable stationary video with zero camera movement / parallax."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = cv2.imread(str(source_image))
    w, h = resolution
    frame = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))

    try:
        for _ in range(num_frames):
            # Extremely tiny sub-pixel jitter (< 0.2 px) to simulate tripod sensor noise
            noise = np.random.normal(0, 0.3, frame.shape).astype(np.int16)
            jittered = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)
            out.write(jittered)
    finally:
        out.release()

    print(f"[Generated Video] Saved stationary zero-parallax video to: {output_path}")
    return output_path


def create_blurred_video(
    source_image: Path,
    output_path: Path,
    num_frames: int = 60,
    fps: int = 30,
    resolution: tuple[int, int] = (960, 640),
) -> Path:
    """Generates an unsuitable video with severe motion blur corrupting feature extraction."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = cv2.imread(str(source_image))
    w, h = resolution
    base_frame = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)

    # Severe directional motion blur kernel
    kernel_size = 45
    kernel = np.zeros((kernel_size, kernel_size))
    kernel[int((kernel_size - 1) / 2), :] = np.ones(kernel_size)
    kernel /= kernel_size
    blurred = cv2.filter2D(base_frame, -1, kernel)

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))

    try:
        for _ in range(num_frames):
            out.write(blurred)
    finally:
        out.release()

    print(f"[Generated Video] Saved severe motion-blur video to: {output_path}")
    return output_path


def main():
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Real Physical Dice Orbital Video
    dice_dir = PROJECT_ROOT / "datasets" / "real_multiview" / "dice"
    dice_imgs = sorted([dice_dir / f"{i:02d}.JPG" for i in range(1, 9)])
    if all(p.exists() for p in dice_imgs):
        create_smooth_orbital_video(
            image_paths=dice_imgs,
            output_path=VIDEOS_DIR / "dice_orbital.mp4",
            fps=30,
            frames_per_view=15,
            resolution=(960, 640),
        )

    # 2. Tactical Flashlight Turntable Video
    fl_dir = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
    fl_imgs = sorted(list(fl_dir.glob("*.png")))
    if fl_imgs:
        create_smooth_orbital_video(
            image_paths=fl_imgs,
            output_path=VIDEOS_DIR / "flashlight_turntable.mp4",
            fps=30,
            frames_per_view=10,
            resolution=(800, 800),
        )

    # 3. Modern Chair Turntable Video
    chair_dir = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images"
    chair_imgs = sorted(list(chair_dir.glob("*.png")))
    if chair_imgs:
        create_smooth_orbital_video(
            image_paths=chair_imgs,
            output_path=VIDEOS_DIR / "chair_turntable.mp4",
            fps=30,
            frames_per_view=10,
            resolution=(800, 800),
        )

    # 4. Mixed Evidence Directory (Video + Supplemental Photos)
    mixed_dir = VIDEOS_DIR / "mixed_dice_evidence"
    mixed_dir.mkdir(parents=True, exist_ok=True)
    if (VIDEOS_DIR / "dice_orbital.mp4").exists():
        import shutil
        shutil.copy2(str(VIDEOS_DIR / "dice_orbital.mp4"), str(mixed_dir / "dice_sweep.mp4"))
        if len(dice_imgs) >= 5:
            shutil.copy2(str(dice_imgs[0]), str(mixed_dir / "closeup_01.JPG"))
            shutil.copy2(str(dice_imgs[4]), str(mixed_dir / "closeup_05.JPG"))
        print(f"[Generated Fixture] Created mixed evidence collection at: {mixed_dir}")

    # 5. Unsuitable Stationary Video
    if dice_imgs and dice_imgs[0].exists():
        create_stationary_video(
            source_image=dice_imgs[0],
            output_path=VIDEOS_DIR / "unsuitable_stationary.mp4",
            num_frames=60,
        )

    # 6. Unsuitable Motion-Blurred Video
    if dice_imgs and dice_imgs[0].exists():
        create_blurred_video(
            source_image=dice_imgs[0],
            output_path=VIDEOS_DIR / "unsuitable_blurred.mp4",
            num_frames=60,
        )


if __name__ == "__main__":
    main()
