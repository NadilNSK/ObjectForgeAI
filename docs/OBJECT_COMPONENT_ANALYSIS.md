# ObjectForge AI — Visible Component Decomposition Analysis
## Open-Vocabulary Component Verification vs. Hardcoded Assumptions

**Document Version:** 1.0.0  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Computer Vision Engineering  

---

### 1. The Ground Truth Principle of Component Verification

A fundamental tenet of ObjectForge AI is that **components must never be hardcoded or fabricated**. An object must never be assumed to possess components simply because they belong to its semantic taxonomy.

In `ComponentAnalyzer` (`engines/vision/component_analyzer.py`):
1. **Candidate Prompt Lists:** Category-specific component lists (`CATEGORY_COMPONENT_PROMPTS`) serve strictly as prompt templates for zero-shot text-grounded queries.
2. **Actual Inference Requirement:** A sub-component is marked as `DETECTED` if and only if the open-vocabulary model (`YoloWorldAdapter`) predicts a localized bounding box with confidence above the detection threshold ($\tau \ge 0.10$).
3. **Explicit Unverified Status:** Queried candidate components that fail to produce confident localized bounding boxes are tagged as `CANDIDATE_UNVERIFIED` with `confidence = 0.0` and `bounding_box_2d = None`.

---

### 2. Evaluated Object Categories & Component Prompts

#### 2.1 Tactical Flashlight (`datasets/test_suite_phase01c2/01_flashlight.jpg`)
- **Queried Candidates:** `emitter head`, `lens`, `power button`, `grip`, `rear cap`, `wrist strap`, `pocket clip`, `main body`.
- **Primary View Observations:**
  - In a side-profile studio shot (`images (4).jpg`), the cylindrical `main body` and knurled `grip` are visible.
  - The optical `lens` and internal parabolic reflector are hidden inside the front aperture and produce zero frontal ray returns.
  - The `power button` is occluded on the opposite side of the tailcap.
  - Result: The system marks unobserved components as `candidate_unverified` and immediately instructs the user to capture axial views in the capture guidance checklist.

#### 2.2 Wooden Side Chair (`datasets/test_suite_phase01c2/02_chair.png`)
- **Queried Candidates:** `seat`, `backrest`, `chair leg`, `armrest`.
- **Inference Verification:** YOLO-World successfully verified the `seat` sub-component ($conf = 0.18$), correctly bounding the horizontal cushion plane, while identifying the chair as armless (`armrest` unverified).

#### 2.3 Oxford Dress Shoe (`datasets/test_suite_phase01c2/05_shoe.png`)
- **Queried Candidates:** `sole`, `upper`, `shoelace`, `heel`, `toe`.
- **Inference Verification:** Localized the dark rubber outsole (`sole`) and upper leather vamp, while generating guidance to photograph the bottom tread.

#### 2.4 Machined Gear Bracket (`datasets/test_suite_phase01c2/06_mechanical_component.png`)
- **Queried Candidates:** `mounting hole`, `cylindrical shaft`, `fastener bolt`, `bracket flange`.
- **Inference Verification:** Localized the circular perimeter flange and through-bore, flagging internal cylindrical surfaces for multi-angle oblique capture.
