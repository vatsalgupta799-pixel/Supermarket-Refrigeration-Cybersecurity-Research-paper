# Final Technical Consistency Report

| Correction Item | Evidence Source | Status |
|---|---|---|
| Completed Table I exact Operational Impact ($I$) formula and documented 6-step sequential calculation order of $L, I, E, C$ (including `attribution == "NONE"` early return) | `src/security/risk_engine.py` (lines 120–202) | **Verified** |
| Clarified `A6` (`S5_gradual_drift`) containment at `tick=403` after attack window `[150, 400]` ends (`large_temp_error = 5.10–6.32 °C`, `risk_score = 0.8749–0.9200`, `persistence_k = 3` over `ticks 401–403`) | `configs/scenarios_v2.yaml`, `results/phase8_final/response_logs.csv`, `results/phase8_final/risk_decisions.csv` | **Verified** |
| Reconciled `50` thermal attack outcomes (`10` thermal outcomes/seed × `5` seeds) + `5` flooding outcomes (`A5`) = `55` total evaluated attack outcomes | `configs/scenarios_v2.yaml`, `results/phase8_final/ground_truth.csv` | **Verified** |
| Clarified event-level detection (`np.any` in `[start_tick, end_tick]` over `55` windows) vs. tick-level detection (over `45,000` ticks/config) and `C3` tick `F1 = 0.3310` vs. event `1.0000` | `src/experiments/evaluate_phase8.py`, `results/phase8_final/config_comparison_5seed.csv` | **Verified** |
| Explained `0.9997` equipment availability across `25` non-attack scenario-seed combinations (`24/25` at `1.0000`; `1/25` `F3_abnormal_defrost` `seed=505` with `4` `containment_triggered` ticks = `0.9933`, `seed=505` mean `0.9987`, 5-seed mean `0.9997`) | `src/experiments/resilience.py`, `src/experiments/evaluate_phase8.py`, `results/phase8_final/resilience_by_scenario.csv`, `results/phase8_final/config_comparison_5seed.csv` | **Verified** |
| Replaced `"zero-leakage"` with `"train/validation/held-out separation"` | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md` | **Verified** |
| Updated Conclusion to state `"100% event detection across 55 evaluated attack outcomes"` | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md`, `results/phase8_final/config_comparison_5seed.csv` | **Verified** |
| Verified Figures 1–3 and Tables I–V are all present, captioned, and cross-referenced consistently | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md`, `results/phase8_final/plots/c0_to_c3_resilience.png`, `results/phase8_final/plots/detector_benchmark.png`, `paper/figures/thermal_spoofing_example.png` | **Verified** |
| Corrected ASR terminology, removed unsupported `0.0000` post-containment evasion claim (`C0`–**C2** lack containment: `N/A`), split `A1`/`A3` rows in Table II, and refined Discussion (`A1`–`A3`, `A2_HMI`) | `src/attacks/injector.py`, `src/experiments/evaluate_phase8.py`, `results/phase8_final/ground_truth.csv` | **Verified** |
| Clarified XAI scope (`shap.TreeExplainer` in 5-seed study; `permutation_perturbation` unit-tested only) | `src/detection/xai.py`, `tests/test_phase8_framework.py` | **Verified** |
| Expanded & verified 7 primary references (`[1]`–`[7]`, including `10.1016/j.dib.2021.107166`) | Publisher/DOI records | **Verified** |
| PDF re-export after final manuscript corrections | Deferred per user instruction (not requested in this pass) | **Pending Re-Export** |
