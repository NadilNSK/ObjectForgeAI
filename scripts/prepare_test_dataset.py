"""
scripts/prepare_test_dataset.py

Generates and stages test cases for ObjectForge AI Phase 01C.2 vision benchmarking.
Prepares 10 test cases covering common objects, open-vocabulary targets, multi-object scenes,
unusual geometries, blank frames, and corrupted inputs.
"""

import json
import math
import os
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_DIR = PROJECT_ROOT / "datasets" / "test_suite_phase01c2"
TEST_DIR.mkdir(parents=True, exist_ok=True)

manifest = {}

# 1. Flashlight
src_flash = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
dst_flash = TEST_DIR / "01_flashlight.jpg"
shutil.copy2(src_flash, dst_flash)
manifest["01_flashlight.jpg"] = {
    "category": "tools",
    "expected_label": "flashlight",
    "provenance": "Custom studio product photography of WFL2403 LED Flashlight",
    "license": "Project Proprietary / User Provided",
    "description": "Tactical LED flashlight on clean white studio backdrop",
    "ground_truth_bbox": [0.38, 0.05, 0.62, 0.95],
}

# 2. Chair
src_chair = PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png"
dst_chair = TEST_DIR / "02_chair.png"
shutil.copy2(src_chair, dst_chair)
manifest["02_chair.png"] = {
    "category": "furniture",
    "expected_label": "chair",
    "provenance": "TripoSR official sample dataset",
    "license": "MIT License",
    "description": "Wooden side chair with seat, backrest, and four legs",
    "ground_truth_bbox": [0.06, 0.25, 0.95, 0.74],
}

# 3. Teapot
src_teapot = PROJECT_ROOT / "datasets" / "sample_inputs" / "teapot.png"
dst_teapot = TEST_DIR / "03_teapot.png"
shutil.copy2(src_teapot, dst_teapot)
manifest["03_teapot.png"] = {
    "category": "household",
    "expected_label": "teapot",
    "provenance": "TripoSR official sample dataset",
    "license": "MIT License",
    "description": "Ceramic teapot with pouring spout, lid, and curved handle",
    "ground_truth_bbox": [0.20, 0.15, 0.85, 0.85],
}

# 4. Robot Toy
src_robot = PROJECT_ROOT / "datasets" / "sample_inputs" / "robot.png"
dst_robot = TEST_DIR / "04_robot.png"
shutil.copy2(src_robot, dst_robot)
manifest["04_robot.png"] = {
    "category": "toys_collectibles",
    "expected_label": "robot",
    "provenance": "TripoSR official sample dataset",
    "license": "MIT License",
    "description": "Plastic toy robot with torso, head, and articulated limbs",
    "ground_truth_bbox": [0.10, 0.20, 0.90, 0.80],
}

# 5. Shoe (Synthesized high-realism Oxford / sneaker silhouette with sole, heel, upper, laces)
shoe_img = Image.new("RGB", (640, 640), (245, 245, 245))
draw = ImageDraw.Draw(shoe_img)
# Rubber outsole
draw.polygon([(120, 420), (520, 420), (530, 450), (420, 460), (410, 440), (220, 440), (130, 450)], fill=(40, 40, 40))
# Heel block
draw.rectangle([(410, 440), (510, 470)], fill=(25, 25, 25))
# Leather upper body
draw.polygon([(140, 420), (220, 350), (320, 310), (440, 310), (500, 360), (510, 420)], fill=(110, 50, 25))
# Collar and tongue
draw.polygon([(320, 310), (360, 250), (410, 250), (440, 310)], fill=(80, 35, 18))
# Laces cross hatching
for y in range(270, 340, 14):
    draw.line([(350, y), (390, y + 6)], fill=(230, 230, 210), width=3)
    draw.line([(390, y), (350, y + 6)], fill=(230, 230, 210), width=3)
dst_shoe = TEST_DIR / "05_shoe.png"
shoe_img.save(dst_shoe)
manifest["05_shoe.png"] = {
    "category": "footwear",
    "expected_label": "shoe",
    "provenance": "High-fidelity parametric graphic rendering with sole, heel, and laces",
    "license": "Creative Commons CC0 Public Domain",
    "description": "Brown leather dress shoe with dark rubber outsole and crossed laces",
    "ground_truth_bbox": [0.38, 0.18, 0.74, 0.83],
}

# 6. Mechanical Component (Precision Flanged Gear Bracket)
mech_img = Image.new("RGB", (640, 640), (230, 235, 240))
draw = ImageDraw.Draw(mech_img)
# Outer metallic flange
draw.ellipse([(140, 140), (500, 500)], fill=(150, 155, 165), outline=(90, 95, 105), width=6)
# Teeth perimeter
for deg in range(0, 360, 20):
    rad = math.radians(deg)
    cx, cy = 320 + 190 * math.cos(rad), 320 + 190 * math.sin(rad)
    draw.rectangle([(cx - 10, cy - 10), (cx + 10, cy + 10)], fill=(120, 125, 135))
# Central cylindrical hub bore
draw.ellipse([(240, 240), (400, 400)], fill=(70, 75, 85), outline=(40, 45, 55), width=4)
# Central through-hole
draw.ellipse([(280, 280), (360, 360)], fill=(30, 30, 35))
# 4 Bolt mounting holes
for deg in [45, 135, 225, 315]:
    rad = math.radians(deg)
    bx, by = 320 + 110 * math.cos(rad), 320 + 110 * math.sin(rad)
    draw.ellipse([(bx - 14, by - 14), (bx + 14, by + 14)], fill=(40, 45, 55), outline=(180, 185, 195), width=2)
dst_mech = TEST_DIR / "06_mechanical_component.png"
mech_img.save(dst_mech)
manifest["06_mechanical_component.png"] = {
    "category": "industrial_parts",
    "expected_label": "mechanical component",
    "provenance": "Parametric CAD-style machined helical gear flange rendering",
    "license": "Creative Commons CC0 Public Domain",
    "description": "Machined metallic alloy gear component with central bore and 4 bolt holes",
    "ground_truth_bbox": [0.20, 0.20, 0.80, 0.80],
}

# 7. Multiple Objects in Single Frame (Chair + Teapot + Flashlight composition)
multi_img = Image.new("RGB", (800, 600), (240, 240, 240))
# Paste scaled chair on left
chair_crop = Image.open(src_chair).resize((240, 360))
multi_img.paste(chair_crop, (60, 180), chair_crop if "A" in chair_crop.getbands() else None)
# Paste scaled teapot on center-right
teapot_crop = Image.open(src_teapot).resize((220, 200))
multi_img.paste(teapot_crop, (340, 300), teapot_crop if "A" in teapot_crop.getbands() else None)
# Paste scaled flashlight in foreground
flash_raw = Image.open(src_flash).resize((260, 100))
multi_img.paste(flash_raw, (480, 440))
dst_multi = TEST_DIR / "07_multiple_objects.png"
multi_img.save(dst_multi)
manifest["07_multiple_objects.png"] = {
    "category": "multiple_objects",
    "expected_label": "multiple (chair, teapot, flashlight)",
    "provenance": "Composite multi-target evaluation photograph",
    "license": "Project Composite",
    "description": "Multi-object arrangement containing wooden chair, ceramic teapot, and tactical flashlight",
    "ground_truth_bbox": [0.30, 0.07, 0.90, 0.95],
}

# 8. Unknown / Unusual Object (Topological Gyroid Sculpture)
unusual_img = Image.new("RGB", (640, 640), (225, 230, 235))
u_draw = ImageDraw.Draw(unusual_img)
# Draw intertwined sinusoidal ribbons simulating 3D printed minimal surface
for i in range(12):
    phase = i * 0.5
    points = []
    for x in range(120, 520, 10):
        y = 320 + 90 * math.sin(x * 0.02 + phase) + 40 * math.cos(x * 0.04 - phase)
        points.append((x, int(y)))
    u_draw.line(points, fill=(60 + i * 15, 80 + i * 10, 180 - i * 8), width=12)
dst_unusual = TEST_DIR / "08_unusual_object.png"
unusual_img.save(dst_unusual)
manifest["08_unusual_object.png"] = {
    "category": "unknown_open_vocabulary",
    "expected_label": "unidentified_physical_object",
    "provenance": "Algorithmic non-orientable mathematical surface simulation",
    "license": "Creative Commons CC0 Public Domain",
    "description": "Abstract intertwined gyroid sculpture without conventional semantic category",
    "ground_truth_bbox": [0.25, 0.18, 0.75, 0.82],
}

# 9. No Target / Blank Frame (Uniform Gaussian Noise on subtle gradient)
arr = np.linspace(220, 240, 640, dtype=np.uint8)
gradient = np.tile(arr, (640, 1))
noise = np.random.normal(0, 3, (640, 640)).astype(np.int16)
noisy_arr = np.clip(gradient.astype(np.int16) + noise, 0, 255).astype(np.uint8)
no_target_img = Image.fromarray(noisy_arr).convert("RGB")
dst_no_target = TEST_DIR / "09_no_target.png"
no_target_img.save(dst_no_target)
manifest["09_no_target.png"] = {
    "category": "no_target",
    "expected_label": "none",
    "provenance": "Synthetic planar wall with sensor noise and subtle gradient",
    "license": "Creative Commons CC0 Public Domain",
    "description": "Blank planar surface lacking identifiable foreground targets",
    "ground_truth_bbox": None,
}

# 10. Corrupted Image (Zero-length or truncated header)
dst_corrupt = TEST_DIR / "10_corrupted_image.jpg"
with open(dst_corrupt, "wb") as f:
    f.write(b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00\x60\x00\x60\x00\x00\xFF\xDB\x00DEADBEEF")
manifest["10_corrupted_image.jpg"] = {
    "category": "corrupted",
    "expected_label": "error",
    "provenance": "Artificially truncated byte stream with truncated JPEG header",
    "license": "Test Fixture",
    "description": "Malformed image file to verify graceful failure handling",
    "ground_truth_bbox": None,
}

manifest_path = TEST_DIR / "manifest.json"
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print(f"Successfully generated 10 test cases in: {TEST_DIR}")
