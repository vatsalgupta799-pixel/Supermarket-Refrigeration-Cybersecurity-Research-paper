# 08 — Phase 8 Implementation Roadmap

Recommended sequential build order for Phase 8 (preserving all Phase 1–6 artifacts):

| Step | Module / Deliverable | Key Work & Verification Gate |
|---|---|---|
| **8.1** | **Digital Twin Extensions (`src/simulator/`)** | Add diurnal ambient temperature curve, sensor drift (`A6`), and equipment fault injectors (`F1`–`F4`). **Gate:** Unit tests verify `F1`–`F4` physics and determinism. |
| **8.2** | **Extended Attack Suite (`src/attacks/`)** | Implement `A6`–`A10` alongside `A1`–`A5` in a new `configs/scenarios_v2.yaml` (preserving `configs/scenarios.yaml` or extending cleanly). **Gate:** Ground-truth logging tests pass. |
| **8.3** | **Model Benchmarking (`src/detection/`)** | Add `OneClassSVM` and `LocalOutlierFactor` wrappers alongside `IsolationForest` and physics residuals. **Gate:** Zero-leakage tests pass for all 3 models. |
| **8.4** | **Explainable AI Layer (`src/detection/xai.py`)** | Integrate `shap` (`TreeExplainer` / permutation fallback) + physics-rule evidence generator. **Gate:** Top-3 feature attribution accuracy test on `A2`, `A4`, `A5`. |
| **8.5** | **Risk-Adaptive Engine & Containment (`src/security/risk_engine.py`)** | Implement $R(L, I, E, C)$, risk tiers, and simulated `C3` containment actions (session revoke, safe-mode fallback) + resilience metrics. **Gate:** `C3` reduces `ASR` and violation duration on `S2b`/`S3` without false-positive shutdowns on `S0`. |
| **8.6** | **Multi-Seed Evaluation & Stats (`src/experiments/evaluate_v2.py`)** | Run 5-seed evaluation (`202`–`606`) across `C0`–`C3`, compute bootstrap CIs, Wilcoxon tests, ROC/PR-AUC, and fault FPR; export to `results/phase8/`. **Gate:** All metrics reproducible. |
| **8.7** | **Dashboard & Thesis Update** | Add `C3` XAI/Risk/Resilience tab to Streamlit dashboard and update thesis manuscript with Phase 8 findings. **Gate:** Full `pytest` suite passes. |
