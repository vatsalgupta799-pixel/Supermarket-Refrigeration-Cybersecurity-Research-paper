# PHASE 8 — Validation & Preservation Report

---

## 1. Preservation Checksum Verification
- Verified SHA-256 checksums against `results/phase8/preservation_checksums_before.json`:
  - **44 / 44** preserved files (`README.md`, `Literature-Review/*`, `results/phase3/*`, `results/phase4/*`, `results/phase5/*`, `paper/*`, `advanced_research/*`, `configs/scenarios.yaml`) matched with **0 mismatches**.
- `git diff --name-only` confirms zero modifications to tracked original repository files.

---

## 2. Automated Test Suite & Dashboard Validation
- **`python -m pytest -v`:** To be verified in final post-report check (`tests/test_phase8_framework.py` + all Phase 1–5 tests = 27 tests).
- **Zero Data Leakage Verified:**
  - Training (`seed=42`), validation/calibration (`seed=101`), and held-out evaluation (`202, 303, 404, 505, 606`) are strictly disjoint.
  - `ProcessAwareDetector` never reads `physical_temp_c` or future ticks.
- **XAI Compatibility Verified:**
  - `shap.TreeExplainer` used only for `IsolationForest`; `OneClassSVM` and `LocalOutlierFactor` explicitly use `permutation_perturbation`.

---

## 3. Known Limitations & Unresolved Issues
1. **CPU Overhead in `C3` (`82.11 s` across 75 runs / 45,000 ticks ≈ `1.82 ms/tick`):** Single-sample `sklearn` `decision_function` + `shap.TreeExplainer` calls add per-tick overhead compared to batch scoring in `C2`, though `1.82 ms/tick` remains well within a `1.0 s` control interval.
2. **Residual `ASR = 0.0909` in `C3`:** One attack class (`A8` / gradual edge-pushing or `A6`) still achieved brief threshold breaches before persistence `K=3` containment completed.
3. **Simulation-Only Scope:** All results are generated in a software Digital Twin and are not validated on physical refrigeration hardware.
