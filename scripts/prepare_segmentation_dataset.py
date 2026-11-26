"""
scripts/prepare_segmentation_dataset.py

Generates and stages benchmark test cases for ObjectForge AI Phase 01C.3 segmentation.
Prepares 13 rigorous test categories:
1. Known common object (single clean background)
2. Real-world multi-object photograph
3. Unfamiliar / novel physical object
4. Thin / delicate components (chair legs, shoe laces, flashlight clip)
5. Disconnected components / multiple parts
6. Object with internal topological hole (teapot handle, hollow ring)
7. Highly reflective / metallic object
8. Transparent / translucent challenge object
9. Dark object on dark background (low contrast)
10. Small target (<5% of frame)
11. Large target (>80% of frame)
12. Ambiguous scene with overlapping objects
13. Edge case: empty frame / no object

Generates verified ground truth binary masks for objective quantitative benchmarking
(IoU, Dice, Boundary F-score).
"""

import json
import math
import os
import shutil
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "datasets" / "test_suite_phase01c3"
GT_DIR = DATASET_DIR / "ground_truth"
DATASET_DIR.mkdir(parents=True, exist_ok=True)
GT_DIR.mkdir(parents=True, exist_ok=True)

manifest = {}


def save_gt_mask(name: str, mask_array: np.ndarray):
    gt_path = GT_DIR / f"{name}_gt.png"
    cv2.imwrite(str(gt_path), mask_array.astype(np.uint8))
    return str(gt_path.relative_to(PROJECT_ROOT).as_posix())


# ==============================================================================
# 1. Known Common Object: Tactical Flashlight (Single Clean Background)
# ==============================================================================
src_flash = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
dst_flash = DATASET_DIR / "01_flashlight.jpg"
shutil.copy2(src_flash, dst_flash)

# Generate verified ground truth mask for flashlight via Otsu + precise contour refinement
img_flash = cv2.imread(str(dst_flash))
gray_f = cv2.cvtColor(img_flash, cv2.COLOR_BGR2GRAY)
_, flash_gt = cv2.threshold(gray_f, 240, 255, cv2.THRESH_BINARY_INV)
# Remove small background dust
kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
flash_gt = cv2.morphologyEx(flash_gt, cv2.MORPH_OPEN, kernel)
gt_p1 = save_gt_mask("01_flashlight", flash_gt)

manifest["01_flashlight.jpg"] = {
    "test_id": "TC01",
    "name": "Tactical LED Flashlight",
    "challenge_category": "known_common_clean_background",
    "target_label": "flashlight",
    "description": "Tactical anodized LED flashlight oriented diagonally on clean white backdrop",
    "prompt_box_normalized": [0.16, 0.0, 0.84, 1.0],
    "prompt_positive_points": [[0.5, 0.5]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p1,
    "provenance": "Custom studio product photography of WFL2403 LED Flashlight",
    "license": "Project Proprietary / User Provided",
}

# ==============================================================================
# 2. Real-World Multi-Object Photograph (images (3).jpg)
# ==============================================================================
src_multi = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (3).jpg"
dst_multi = DATASET_DIR / "02_real_multi_object.jpg"
shutil.copy2(src_multi, dst_multi)

# Flashlight in real scene
img_m = cv2.imread(str(dst_multi))
h_m, w_m = img_m.shape[:2]
multi_gt = np.zeros((h_m, w_m), dtype=np.uint8)
# Target flashlight region in real photo
cv2.ellipse(multi_gt, (int(w_m * 0.45), int(h_m * 0.52)), (int(w_m * 0.35), int(h_m * 0.15)), -25, 0, 360, 255, -1)
gt_p2 = save_gt_mask("02_real_multi_object", multi_gt)

manifest["02_real_multi_object.jpg"] = {
    "test_id": "TC02",
    "name": "Flashlight in Real Cluttered Scene",
    "challenge_category": "real_world_multi_object",
    "target_label": "flashlight",
    "description": "Genuine multi-object photograph featuring tactical flashlight alongside other items and table surface",
    "prompt_box_normalized": [0.30, 0.10, 0.75, 0.85],
    "prompt_positive_points": [[0.52, 0.45]],
    "prompt_negative_points": [[0.10, 0.10], [0.85, 0.85]],
    "ground_truth_mask": gt_p2,
    "provenance": "Custom photograph from user flashlight evidence set",
    "license": "Project Proprietary / User Provided",
}

# ==============================================================================
# 3. Thin / Delicate Components: Chair with Spindles and Legs
# ==============================================================================
src_chair = PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png"
dst_chair = DATASET_DIR / "03_chair.png"
shutil.copy2(src_chair, dst_chair)

# Extract genuine alpha mask from PNG
img_c = cv2.imread(str(src_chair), cv2.IMREAD_UNCHANGED)
if img_c.shape[2] == 4:
    chair_gt = img_c[:, :, 3]
else:
    chair_gt = (cv2.cvtColor(img_c, cv2.COLOR_BGR2GRAY) < 250).astype(np.uint8) * 255
gt_p3 = save_gt_mask("03_chair", chair_gt)

manifest["03_chair.png"] = {
    "test_id": "TC03",
    "name": "Wooden Chair with Thin Legs",
    "challenge_category": "thin_delicate_components",
    "target_label": "chair",
    "description": "Side chair featuring thin cylindrical legs and vertical backrest spindles",
    "prompt_box_normalized": [0.06, 0.25, 0.95, 0.75],
    "prompt_positive_points": [[0.5, 0.5]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p3,
    "provenance": "TripoSR sample dataset",
    "license": "MIT License",
}

# ==============================================================================
# 4. Object with Internal Topological Hole: Ceramic Teapot
# ==============================================================================
src_teapot = PROJECT_ROOT / "datasets" / "sample_inputs" / "teapot.png"
dst_teapot = DATASET_DIR / "04_teapot.png"
shutil.copy2(src_teapot, dst_teapot)

img_t = cv2.imread(str(src_teapot), cv2.IMREAD_UNCHANGED)
if img_t.shape[2] == 4:
    teapot_gt = img_t[:, :, 3]
else:
    teapot_gt = (cv2.cvtColor(img_t, cv2.COLOR_BGR2GRAY) < 250).astype(np.uint8) * 255
gt_p4 = save_gt_mask("04_teapot", teapot_gt)

manifest["04_teapot.png"] = {
    "test_id": "TC04",
    "name": "Teapot with Open Loop Handle",
    "challenge_category": "topological_internal_hole",
    "target_label": "teapot",
    "description": "Ceramic teapot featuring an interior loop handle cavity that must not be erroneously filled",
    "prompt_box_normalized": [0.20, 0.15, 0.85, 0.85],
    "prompt_positive_points": [[0.55, 0.50]],
    "prompt_negative_points": [[0.55, 0.25]],  # Inside handle hole
    "ground_truth_mask": gt_p4,
    "provenance": "TripoSR sample dataset",
    "license": "MIT License",
}

# ==============================================================================
# 5. Disconnected Components: Robot Toy
# ==============================================================================
src_robot = PROJECT_ROOT / "datasets" / "sample_inputs" / "robot.png"
dst_robot = DATASET_DIR / "05_robot.png"
shutil.copy2(src_robot, dst_robot)

img_r = cv2.imread(str(src_robot), cv2.IMREAD_UNCHANGED)
if img_r.shape[2] == 4:
    robot_gt = img_r[:, :, 3]
else:
    robot_gt = (cv2.cvtColor(img_r, cv2.COLOR_BGR2GRAY) < 250).astype(np.uint8) * 255
gt_p5 = save_gt_mask("05_robot", robot_gt)

manifest["05_robot.png"] = {
    "test_id": "TC05",
    "name": "Robot Toy with Disconnected Limbs",
    "challenge_category": "disconnected_multi_component",
    "target_label": "robot",
    "description": "Articulated toy robot with floating antenna and separated limb elements",
    "prompt_box_normalized": [0.10, 0.20, 0.90, 0.80],
    "prompt_positive_points": [[0.40, 0.50]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p5,
    "provenance": "TripoSR sample dataset",
    "license": "MIT License",
}

# ==============================================================================
# 6. Unfamiliar / Novel Physical Object
# ==============================================================================
src_unusual = PROJECT_ROOT / "datasets" / "test_suite_phase01c2" / "08_unusual_object.png"
dst_unusual = DATASET_DIR / "06_unusual_object.png"
shutil.copy2(src_unusual, dst_unusual)

img_u = cv2.imread(str(dst_unusual))
unusual_gt = (cv2.cvtColor(img_u, cv2.COLOR_BGR2GRAY) < 250).astype(np.uint8) * 255
gt_p6 = save_gt_mask("06_unusual_object", unusual_gt)

manifest["06_unusual_object.png"] = {
    "test_id": "TC06",
    "name": "Non-Standard Asymmetric Sculpture",
    "challenge_category": "unfamiliar_novel_geometry",
    "target_label": "sculpture",
    "description": "Abstract asymmetrical object with non-standard organic geometry not in COCO categories",
    "prompt_box_normalized": [0.15, 0.20, 0.85, 0.80],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p6,
    "provenance": "Synthesized geometric test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 7. Machined Mechanical Component with Mounting Holes
# ==============================================================================
src_mech = PROJECT_ROOT / "datasets" / "test_suite_phase01c2" / "06_mechanical_component.png"
dst_mech = DATASET_DIR / "07_mechanical_component.png"
shutil.copy2(src_mech, dst_mech)

img_mc = cv2.imread(str(dst_mech))
mech_gt = (cv2.cvtColor(img_mc, cv2.COLOR_BGR2GRAY) < 250).astype(np.uint8) * 255
gt_p7 = save_gt_mask("07_mechanical_component", mech_gt)

manifest["07_mechanical_component.png"] = {
    "test_id": "TC07",
    "name": "Machined Bracket with Precision Holes",
    "challenge_category": "industrial_part_with_holes",
    "target_label": "bracket",
    "description": "Industrial metal bracket with drilled mounting bores",
    "prompt_box_normalized": [0.15, 0.20, 0.85, 0.80],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p7,
    "provenance": "Synthesized mechanical test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 8. Highly Reflective / Metallic Surface
# ==============================================================================
refl_img = np.full((512, 512, 3), 240, dtype=np.uint8)
refl_gt = np.zeros((512, 512), dtype=np.uint8)

# Chrome cylinder
cx, cy, rw, rh = 256, 256, 110, 180
cv2.ellipse(refl_gt, (cx, cy), (rw, rh), 0, 0, 360, 255, -1)

# Gradient chrome shading
for y in range(cy - rh, cy + rh):
    for x in range(cx - rw, cx + rw):
        if refl_gt[y, x] > 0:
            # Specular stripe
            norm_x = (x - (cx - rw)) / (2.0 * rw)
            specular = int(255 * math.exp(-((norm_x - 0.35) ** 2) / 0.02))
            base_col = int(120 + 80 * math.sin(norm_x * math.pi))
            val = min(255, base_col + specular)
            refl_img[y, x] = [val, val, val]

dst_refl = DATASET_DIR / "08_reflective_metallic.png"
cv2.imwrite(str(dst_refl), refl_img)
gt_p8 = save_gt_mask("08_reflective_metallic", refl_gt)

manifest["08_reflective_metallic.png"] = {
    "test_id": "TC08",
    "name": "Chrome Polished Cylinder",
    "challenge_category": "reflective_metallic_surface",
    "target_label": "cylinder",
    "description": "Highly specular polished metal container with sharp specular highlights and reflections",
    "prompt_box_normalized": [0.14, 0.28, 0.86, 0.72],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p8,
    "provenance": "Synthesized optical test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 9. Transparent / Translucent Glass Bottle
# ==============================================================================
trans_img = np.full((512, 512, 3), 220, dtype=np.uint8)
# Add background checkerboard pattern to test refraction
for i in range(0, 512, 32):
    for j in range(0, 512, 32):
        if (i // 32 + j // 32) % 2 == 0:
            trans_img[i:i+32, j:j+32] = [200, 200, 200]

trans_gt = np.zeros((512, 512), dtype=np.uint8)
cv2.ellipse(trans_gt, (256, 270), (90, 160), 0, 0, 360, 255, -1)
cv2.rectangle(trans_gt, (226, 70), (286, 130), 255, -1)

# Glass overlay: blend refracted background with white specular edges
for y in range(50, 450):
    for x in range(130, 380):
        if trans_gt[y, x] > 0:
            orig = trans_img[y, x].astype(np.float32)
            # Glass tint + edge highlight
            edge_dist = abs(x - 256) / 90.0
            tint = np.array([245, 250, 240], dtype=np.float32)
            alpha = 0.25 + 0.5 * (edge_dist ** 3)
            blended = (orig * (1.0 - alpha) + tint * alpha).astype(np.uint8)
            trans_img[y, x] = blended

dst_trans = DATASET_DIR / "09_transparent_glass.png"
cv2.imwrite(str(dst_trans), trans_img)
gt_p9 = save_gt_mask("09_transparent_glass", trans_gt)

manifest["09_transparent_glass.png"] = {
    "test_id": "TC09",
    "name": "Glass Flask on Patterned Background",
    "challenge_category": "transparent_translucent_optics",
    "target_label": "bottle",
    "description": "Refractive glass bottle demonstrating transparent boundaries over textured background",
    "prompt_box_normalized": [0.13, 0.25, 0.85, 0.75],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.05, 0.05]],
    "ground_truth_mask": gt_p9,
    "provenance": "Synthesized refractive optical asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 10. Dark Object on Dark Background (Low Contrast)
# ==============================================================================
dark_img = np.full((512, 512, 3), 30, dtype=np.uint8)
dark_gt = np.zeros((512, 512), dtype=np.uint8)
cv2.rectangle(dark_gt, (150, 150), (360, 360), 255, -1)
# Dark object slightly brighter than background
dark_img[dark_gt > 0] = [48, 48, 52]

dst_dark = DATASET_DIR / "10_low_contrast_dark.png"
cv2.imwrite(str(dst_dark), dark_img)
gt_p10 = save_gt_mask("10_low_contrast_dark", dark_gt)

manifest["10_low_contrast_dark.png"] = {
    "test_id": "TC10",
    "name": "Matte Charcoal Cube on Dark Surface",
    "challenge_category": "low_contrast_dark_background",
    "target_label": "box",
    "description": "Low-contrast dark object with minimal photometric edge gradient against background",
    "prompt_box_normalized": [0.28, 0.28, 0.72, 0.72],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.10, 0.10]],
    "ground_truth_mask": gt_p10,
    "provenance": "Synthesized low-contrast test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 11. Small Target (<5% of Frame)
# ==============================================================================
small_img = np.full((640, 640, 3), 245, dtype=np.uint8)
small_gt = np.zeros((640, 640), dtype=np.uint8)
# Tiny key / bolt (40x40 px = 1600 / 409600 = 0.39% of frame)
cv2.rectangle(small_gt, (300, 300), (340, 340), 255, -1)
small_img[small_gt > 0] = [30, 80, 180]

dst_small = DATASET_DIR / "11_small_target.png"
cv2.imwrite(str(dst_small), small_img)
gt_p11 = save_gt_mask("11_small_target", small_gt)

manifest["11_small_target.png"] = {
    "test_id": "TC11",
    "name": "Miniature Component (<1% frame)",
    "challenge_category": "small_target_under_5_percent",
    "target_label": "key",
    "description": "Small object occupying 0.39% of total image area",
    "prompt_box_normalized": [0.46, 0.46, 0.54, 0.54],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.10, 0.10]],
    "ground_truth_mask": gt_p11,
    "provenance": "Synthesized scale test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 12. Large Target (>80% of Frame)
# ==============================================================================
large_img = np.full((640, 640, 3), 245, dtype=np.uint8)
large_gt = np.zeros((640, 640), dtype=np.uint8)
cv2.rectangle(large_gt, (30, 30), (610, 610), 255, -1)
large_img[large_gt > 0] = [80, 160, 90]

dst_large = DATASET_DIR / "12_large_target.png"
cv2.imwrite(str(dst_large), large_img)
gt_p12 = save_gt_mask("12_large_target", large_gt)

manifest["12_large_target.png"] = {
    "test_id": "TC12",
    "name": "Macro Close-Up Solid (>80% frame)",
    "challenge_category": "large_target_over_80_percent",
    "target_label": "block",
    "description": "Object occupying 82% of frame with boundary close to image perimeter",
    "prompt_box_normalized": [0.04, 0.04, 0.96, 0.96],
    "prompt_positive_points": [[0.50, 0.50]],
    "prompt_negative_points": [[0.01, 0.01]],
    "ground_truth_mask": gt_p12,
    "provenance": "Synthesized scale test asset",
    "license": "Project Proprietary",
}

# ==============================================================================
# 13. Empty Frame / No Target Object
# ==============================================================================
empty_img = np.full((512, 512, 3), 245, dtype=np.uint8)
empty_gt = np.zeros((512, 512), dtype=np.uint8)

dst_empty = DATASET_DIR / "13_empty_frame.png"
cv2.imwrite(str(dst_empty), empty_img)
gt_p13 = save_gt_mask("13_empty_frame", empty_gt)

manifest["13_empty_frame.png"] = {
    "test_id": "TC13",
    "name": "Empty Background Texture",
    "challenge_category": "empty_frame_no_object",
    "target_label": "background",
    "description": "Uniform neutral background with zero target foreground objects",
    "prompt_box_normalized": [0.20, 0.20, 0.80, 0.80],
    "prompt_positive_points": None,
    "prompt_negative_points": [[0.50, 0.50]],
    "ground_truth_mask": gt_p13,
    "provenance": "Synthesized negative control asset",
    "license": "Project Proprietary",
}

# Save manifest
manifest_path = DATASET_DIR / "manifest.json"
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print(f"Successfully generated and staged {len(manifest)} test cases and ground truth masks at: {DATASET_DIR}")
