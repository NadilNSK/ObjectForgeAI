"""
scripts/eval_baseline.py

Runs quality evaluation across all Phase 01 baseline reconstructions.
"""
import sys
from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.evaluate_quality import evaluate_reconstruction_quality

runs = [
    ("run-001-chair-fast", "datasets/sample_inputs/chair.png", "artifacts/reconstructions/run-001-chair-fast/processed_input.png", "artifacts/reconstructions/run-001-chair-fast/model.glb"),
    ("run-002-teapot-balanced", "datasets/sample_inputs/teapot.png", "artifacts/reconstructions/run-002-teapot-balanced/processed_input.png", "artifacts/reconstructions/run-002-teapot-balanced/model.glb"),
    ("run-003-robot-fast", "datasets/sample_inputs/robot.png", "artifacts/reconstructions/run-003-robot-fast/processed_input.png", "artifacts/reconstructions/run-003-robot-fast/model.glb"),
    ("run-004-chair-cpu", "datasets/sample_inputs/chair.png", "artifacts/reconstructions/run-004-chair-cpu/processed_input.png", "artifacts/reconstructions/run-004-chair-cpu/model.glb"),
]

for rid, orig, prep, mpath in runs:
    res = evaluate_reconstruction_quality(
        mesh_path=Path(mpath),
        original_image_path=Path(orig),
        preprocessed_image_path=Path(prep) if Path(prep).exists() else None,
        output_dir=Path("artifacts/phase01b/quality_reports/phase01_baseline") / rid,
        run_id=rid
    )
    print(f"Evaluated {rid}: {res['quality_rating']} | Faces: {res['structural_metrics']['face_count']} | IoU: {res['quality_metrics'].get('silhouette_iou', 0):.4f}")
