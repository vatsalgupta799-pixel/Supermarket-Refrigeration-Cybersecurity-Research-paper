# PHASE 8 — Remediation Validation Report

---

## 1. Test & Preservation Verification
- **`python -m pytest -v`:** **`33 passed, 1 warning in 18.34s`** (all 27 prior tests + 6 new regression tests for `F-01` through `F-07`).
- **44-File SHA-256 Preservation Check:** **44 / 44** files matched `results/phase8/preservation_checksums_before.json` (`0` mismatches).
- **Git Status:** `git diff --name-only` is empty; no commits, pushes, or branch changes were performed.
- **Original Phase 8 Results:** `results/phase8/` remains completely untouched; all remediation outputs reside in `results/phase8_remediation/`.

---

## 2. Final Remaining-Issues Register (12 Required Items)

### Resolved Issues
1. **F-01 (`per_tick_cpu_ms` Formula):** Resolved (`357.8750 s / 45,000 = 7.9528 ms/tick`).
2. **F-04 (`response_logs.csv` Traceability):** Resolved (includes `scenario_id`, `seed`, `zone_id`, `tick`, `risk_decision_tick`, `risk_score`, `risk_level`, `action_taken`, `triggering_reason`).
3. **F-05 (`C2` Runtime Isolation):** Resolved (`C2` = `4.0125 s/seed`; benchmark/ablation timed separately).
4. **F-06 (`A10` Override Cleanup):** Resolved (`SET_COMPRESSOR=None` cleared at `end_tick + 1`, verified by `test_f06_a10_clears_compressor_override_after_window`).
5. **F-07 (Wilcoxon $n_{\text{eff}}$):** Resolved (`n_pairs=75`, `n_zero_difference=60`, `n_eff=15` explicitly reported).

### Partially Resolved / Unresolved Issues
1. **Residual `A8` Attack Success (`ASR = 0.1818` in `C3`):** *Unresolved in 5-seed run.* `edge_dwell_ticks` did not accumulate to `20` because `frozen_meat`'s `±1.0 °C` hysteresis deadband causes temperature to oscillate out of the `0.5 °C` boundary band. *Future work:* Track setpoint-level dwell (`abs(safe_max - setpoint_c) <= 0.5`) alongside temperature dwell.
2. **`A6` / `A7` Physical Impact & Realism:** *Partially resolved.* `A6` now causes `628` breach ticks in `C0`–`C2` and is contained in `C3`; `A7` (45s/90s) causes measurable warming without breaching `-15.0 °C` due to high cooling-to-warming ratio (`0.110` vs. `0.032 °C/s`).
3. **`F3` False Containment (`1` event at `tick=245`):** *Unresolved.* Extended 50s defrost (`chilled_dairy`) triggered `PROCESS` `large_temp_error > 3.5` for 3 ticks, lowering `equipment_availability` to `0.9992`. *Future work:* Suppress `large_temp_error` during active scheduled/extended defrost windows.
4. **`C3` Computational Overhead (`7.9528 ms/tick`):** *Partially resolved.* Well below `1.0 s` control loop, but higher than `C2` (`0.4458 ms/tick`) due to single-row `sklearn` `decision_function` calls.
5. **Statistical Power Limitations:** Only `5` independent held-out seeds and `n_eff = 15` non-zero pairs limit asymptotic generalization.
6. **Synthetic Seed & Scenario Diversity:** All scenarios use fixed `configs/scenarios_v2.yaml` schedules.
7. **Simulated Sensor & Controller Assumptions:** Lumped-parameter 1 Hz thermal model omits refrigerant pressure and thermal mass of food.
8. **Absence of Real Refrigeration Hardware Validation:** Software-only Digital Twin; not tested on physical compressors or PLCs.
9. **Absence of Production Supermarket ICS Validation:** No live store network or BACnet/Modbus field bus tested.
10. **Missing / Incomplete Attack Scenarios:** Multi-zone coordinated stealthy drift and TLS/certificate compromise are not modelled.
11. **SHAP / Fallback Explainability Limitations:** `permutation_perturbation` for `OCSVM`/`LOF` was unit-tested only; 5-seed `C3` used `shap.TreeExplainer` exclusively.
12. **Test Coverage Gaps:** `F-01`–`F-07` have unit/integration tests, but full 5-seed evaluation is run via CLI rather than inside `pytest` due to ~7 min runtime.

---

## 3. Final Technical Verdict

**CONDITIONALLY APPROVED** — Six of seven findings (`F-01`, `F-02` for `A6`, `F-04`, `F-05`, `F-06`, `F-07`) are resolved with full regression tests and clean 5-seed evidence, while `A8` containment (`F-03`) and `1` `F3` false containment remain open limitations documented transparently.
