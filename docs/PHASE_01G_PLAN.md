# ObjectForge AI — Phase 01G Engineering Plan
## Reconstruction Accuracy Benchmarking Against Ground-Truth CAD and Calibrated Geometry

---

## 1. Executive Summary & Objective

The objective of **Phase 01G** is to establish a rigorous, reproducible, mathematically grounded accuracy evaluation and benchmarking harness for ObjectForge AI. This suite directly compares all five reconstruction and optimization modalities:
1. **Single-Image AI** (`TripoSREngineAdapter`)
2. **Multi-View Photogrammetry** (`TexturedReconstructor`)
3. **Video-to-3D** (`VideoReconstructor`)
4. **Hybrid AI** (`HybridReconstructor`)
5. **Optimized Production Asset** (`AssetOptimizer`)

against verified, independent physical ground-truth reference models with calibrated dimensions and documented provenance:
- **Calibrated D6 Precision Die:** $16.0 \text{ mm} \times 16.0 \text{ mm} \times 16.0 \text{ mm}$, Mitutoyo 500-196-30 digital caliper measurement ($\pm 0.02 \text{ mm}$).
- **Calibrated WFL2403 Tactical LED Flashlight:** Head $\varnothing 38.0 \text{ mm}$, Barrel $\varnothing 26.0 \text{ mm}$, Tail $\varnothing 28.0 \text{ mm}$, Total Length $142.0 \text{ mm}$, manufacturer technical blueprint specification.
- **Scandinavian Modern Chair:** Architectural parametric CAD model ($450 \text{ mm} \times 450 \text{ mm} \times 860 \text{ mm}$).

---

## 2. Mathematical Metric Formulations

### 2.1 Symmetric Point-to-Point Chamfer Distance
Let $\mathcal{P} = \{p_i\}_{i=1}^{M}$ be surface points sampled from reconstructed mesh $\mathcal{M}_{\text{recon}}$, and $\mathcal{Q} = \{q_j\}_{j=1}^{N}$ be surface points sampled from ground-truth CAD reference $\mathcal{M}_{\text{gt}}$.

$$\text{CD}(\mathcal{P}, \mathcal{Q}) = \frac{1}{2} \left( \frac{1}{M} \sum_{p \in \mathcal{P}} \min_{q \in \mathcal{Q}} \|p - q\|_2 + \frac{1}{N} \sum_{q \in \mathcal{Q}} \min_{p \in \mathcal{P}} \|q - p\|_2 \right)$$

For provenance-aware evaluation, $\mathcal{P}$ is partitioned into observed surfaces $\mathcal{P}_{\text{obs}}$ and AI-estimated surfaces $\mathcal{P}_{\text{ai}}$:
$$\text{CD}_{\text{obs}} = \frac{1}{|\mathcal{P}_{\text{obs}}|} \sum_{p \in \mathcal{P}_{\text{obs}}} \min_{q \in \mathcal{Q}} \|p - q\|_2, \quad \text{CD}_{\text{ai}} = \frac{1}{|\mathcal{P}_{\text{ai}}|} \sum_{p \in \mathcal{P}_{\text{ai}}} \min_{q \in \mathcal{Q}} \|p - q\|_2$$

### 2.2 95th-Percentile Two-Sided Hausdorff Distance
To resist boundary noise and isolated outliers while capturing the true maximum surface deviation:
$$d(p, \mathcal{Q}) = \min_{q \in \mathcal{Q}} \|p - q\|_2, \quad d(q, \mathcal{P}) = \min_{p \in \mathcal{P}} \|q - p\|_2$$
$$H_{95}(\mathcal{P}, \mathcal{Q}) = \max \left( \text{percentile}_{95} \{d(p, \mathcal{Q})\}, \text{percentile}_{95} \{d(q, \mathcal{P})\} \right)$$

### 2.3 Surface Precision, Recall (Completeness), and Harmonic F-Score
For distance threshold $\tau$:
$$\text{Precision}(\tau) = \frac{|\{p \in \mathcal{P} \mid d(p, \mathcal{Q}) \le \tau\}|}{M}, \quad \text{Recall}(\tau) = \frac{|\{q \in \mathcal{Q} \mid d(q, \mathcal{P}) \le \tau\}|}{N}$$
$$F_1(\tau) = \frac{2 \cdot \text{Precision}(\tau) \cdot \text{Recall}(\tau)}{\text{Precision}(\tau) + \text{Recall}(\tau) + \epsilon}$$
Evaluated across thresholds $\tau \in \{0.01 \cdot \text{diag}_{\text{gt}}, 0.02 \cdot \text{diag}_{\text{gt}}, 0.05 \cdot \text{diag}_{\text{gt}}\}$.

### 2.4 Rotation-Invariant Scale and Alignment
To compare meshes fairly across scale-ambiguous photogrammetry (SfM) and normalized AI generators:
1. **Scale Alignment:** Measured via ratio of root-mean-square (RMS) radial distances from surface point centroids:
   $$s = \frac{\text{RMS}(\mathcal{Q})}{\text{RMS}(\mathcal{P})} = \frac{\sqrt{\frac{1}{N} \sum \|q_j - \bar{q}\|^2}}{\sqrt{\frac{1}{M} \sum \|p_i - \bar{p}\|^2}}$$
   Because Euclidean rotation is an isometry ($R^T R = I$), $s$ is strictly rotation-invariant.
2. **Rigid ICP Alignment:** Iterative closest point using `scipy.spatial.cKDTree` and Kabsch SVD algorithm on correspondence pairs.

---

## 3. Architecture & Contract Additions

The benchmark system implements 4 new versioned Pydantic v2 domain models in `packages/contracts/models.py`:
- `AccuracyMetricSet`: Geometric accuracy metrics (CD, $H_{95}$, Precision, Recall, $F_1$, Dimensional $\Delta X, \Delta Y, \Delta Z$, Diagonal Error %).
- `PhotometricMetricSet`: 2D multi-view consistency (Silhouette IoU, PSNR, SSIM, Texture Coverage %).
- `ReconstructionModeBenchmarkResult`: Per-modality record capturing geometry, photometrics, runtime, RAM, compute device, and Blender validation.
- `AccuracyBenchmarkReport`: Consolidated master report aggregating per-mode comparative tables and failure case analysis.

Total exported JSON schemas in `artifacts/contracts_schemas/`: **63 schemas**.

---

## 4. Work Breakdown & Execution Strategy

1. **Step 1:** Generate verifiable ground-truth CAD reference meshes and metadata spec (`scripts/generate_ground_truth_references.py`).
2. **Step 2:** Implement evaluation engines (`engines/evaluation/accuracy_evaluator.py`, `engines/evaluation/photometric_evaluator.py`).
3. **Step 3:** Implement automated unit and integration tests (`tests/unit/test_accuracy_evaluator.py`, `tests/unit/test_photometric_evaluator.py`, `tests/integration/test_accuracy_benchmarking.py`).
4. **Step 4:** Implement master benchmarking CLI (`scripts/benchmark_accuracy.py`).
5. **Step 5:** Execute benchmark suite across all 5 modalities and negative failure conditions.
6. **Step 6:** Run full project regression test suite (183 tests).
7. **Step 7:** Compile comprehensive reports and handover to Phase 02.
