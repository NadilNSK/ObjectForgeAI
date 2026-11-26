# ObjectForge AI — Phase 01C.3B Benchmark Results

- **Timestamp**: `2026-11-26 12:47:39 UTC`
- **Hardware Environment**: `CPU (System Python 3.14.0 / PyTorch 2.12.0+cpu)`
- **Total Test Cases**: `13` across Dev, Val, and Held-Out Eval splits.

## 1. Overall Model Performance Summary

| Model | Mean IoU (All) | Mean IoU (FG Only) | Boundary F1 | Precision | Recall | Avg Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **FastSAM-s** | `0.4226` | `0.4578` | `0.3669` | `0.7422` | `0.4544` | `1875.5` |
| **SAM 2.1 Tiny** | `0.6779` | `0.7343` | `0.5734` | `0.9138` | `0.6836` | `1717.9` |
| **GrabCut** | `0.7711` | `0.7520` | `0.6809` | `0.9892` | `0.7794` | `656.3` |
| **Adaptive Planner** | `0.6755` | `0.7318` | `0.5734` | `0.9133` | `0.6815` | `1699.8` |

> [!NOTE]
> **Empty-Frame Isolation**: As required, TC13 (empty frame) is reported separately to prevent artificial inflation of foreground segmentation averages.

## 2. Flashlight Benchmark Remediation (Task 16)

| Model | IoU | Boundary F1 | Precision | Recall | Status | Action |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **FastSAM-s** | `0.6026` | `0.5049` | `0.6068` | `0.9886` | `SUCCESS_WITH_WARNINGS` | `RETAIN_BACKGROUND_FOR_REGISTRATION` |
| **SAM 2.1 Tiny** | `0.8550` | `0.8651` | `1.0000` | `0.8550` | `SUCCESS` | `USE_ORIGINAL_IMAGE_AND_MASK` |
| **GrabCut** | `0.9772` | `0.9924` | `0.9998` | `0.9774` | `SUCCESS` | `USE_ORIGINAL_IMAGE_AND_MASK` |
| **Adaptive Planner** | `0.8550` | `0.8651` | `1.0000` | `0.8550` | `SUCCESS` | `USE_ORIGINAL_IMAGE_AND_MASK` |

## 3. Per-Case Granular Results

| ID | Object | Split | FastSAM IoU | SAM 2.1 IoU | GrabCut IoU | Adaptive IoU | Status | Visual Strip |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `TC01` | Tactical LED Flashlight | `dev` | `0.603` | `0.855` | `0.977` | `0.855` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC01_01_flashlight_comparison.png) |
| `TC02` | Flashlight in Real Cluttered Scene | `eval_heldout` | `0.024` | `0.605` | `0.553` | `0.604` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC02_02_real_multi_object_comparison.png) |
| `TC03` | Wooden Chair with Thin Legs | `dev` | `0.320` | `0.973` | `0.967` | `0.973` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC03_03_chair_comparison.png) |
| `TC04` | Teapot with Open Loop Handle | `val` | `0.804` | `0.210` | `0.233` | `0.210` | `NEEDS_USER_CORRECTION` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC04_04_teapot_comparison.png) |
| `TC05` | Robot Toy with Disconnected Limbs | `val` | `0.761` | `0.757` | `0.890` | `0.757` | `NEEDS_USER_CORRECTION` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC05_05_robot_comparison.png) |
| `TC06` | Non-Standard Asymmetric Sculpture | `eval_heldout` | `0.001` | `0.178` | `0.139` | `0.178` | `SUCCESS_WITH_WARNINGS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC06_06_unusual_object_comparison.png) |
| `TC07` | Machined Bracket with Precision Holes | `dev` | `0.050` | `0.265` | `0.266` | `0.265` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC07_07_mechanical_component_comparison.png) |
| `TC08` | Chrome Polished Cylinder | `dev` | `0.993` | `0.991` | `0.999` | `0.994` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC08_08_reflective_metallic_comparison.png) |
| `TC09` | Glass Flask on Patterned Background | `val` | `0.001` | `0.992` | `1.000` | `0.992` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC09_09_transparent_glass_comparison.png) |
| `TC10` | Matte Charcoal Cube on Dark Surface | `val` | `0.986` | `0.997` | `1.000` | `0.996` | `SUCCESS_WITH_WARNINGS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC10_10_low_contrast_dark_comparison.png) |
| `TC11` | Miniature Component (<1% frame) | `eval_heldout` | `0.951` | `0.998` | `1.000` | `0.969` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC11_11_small_target_comparison.png) |
| `TC12` | Macro Close-Up Solid (>80% frame) | `eval_heldout` | `0.000` | `0.990` | `1.000` | `0.990` | `SUCCESS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC12_12_large_target_comparison.png) |
| `TC13` | Empty Background Texture | `eval_heldout` | `0.000` | `0.000` | `1.000` | `0.000` | `SUCCESS_WITH_WARNINGS` | [Strip](file:///D:/My Projects/ObjectForgeAI/artifacts/phase01c3b/visual_comparisons/TC13_13_empty_frame_comparison.png) |
