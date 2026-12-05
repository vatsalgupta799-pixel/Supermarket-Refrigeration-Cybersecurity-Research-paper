# PHASE 8 — Remediation Report (F-01 through F-07)

**Project:** An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems  
**Output Directory:** `results/phase8_remediation/` (original `results/phase8/` and all 44 Phase 1–7 protected files preserved untouched)

---

## 1. Executive Summary

All seven audit findings (**F-01** through **F-07**) were investigated, implemented, regression-tested (**33/33** Pytest tests passing), and re-evaluated across 5 held-out seeds (`202, 303, 404, 505, 606`).

- **Resolved:** `F-01` (CPU/tick formula), `F-04` (`response_logs.csv` traceability), `F-05` (`C2` runtime isolation), `F-06` (`A10` post-window cleanup), `F-07` (`n_eff` / `n_zero_difference` statistical reporting), and `F-02` (`A6` closed-loop sensor drift now causes real physical breaches in `C0`–`C2` and is contained in `C3`; `A7` 45s pulse dynamics investigated and documented honestly).
- **Partially Resolved / Unresolved:** `F-03` (`edge_dwell_ticks` contextual feature implemented and unit-tested, with `defrost_on` protection, but under `seed=101` validation calibration `A8` oscillates across the `±1.0 °C` hysteresis deadband rather than dwelling continuously within `0.5 °C`, so `A8` remained uncontained in `C3` without lowering the `Critical` threshold).

---

## 2. Finding-by-Finding Remediation Summary

| Finding | Root Cause | Code / Config Change | Status |
|---|---|---|---|
| **F-01 (Critical)** | Per-seed CPU (`82.1125 s`) was divided by 5-seed ticks (`45,000`) instead of `total_cpu_s / 45000`. | [evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py): Added `runtime_summary.csv` with `total_cpu_s`, `mean_seed_cpu_s`, `total_evaluated_ticks`, and `per_tick_cpu_ms`. | **Resolved** |
| **F-02 (High)** | `ZoneSimulator` read `physical_temp_c` directly; `A7` 20s pulse was too short. | [digital_twin.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/simulator/digital_twin.py): Added closed-loop `_last_measured_temp_c` control in `DigitalTwinZoneSimulator` (original `ZoneSimulator` untouched). [scenarios_v2.yaml](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/configs/scenarios_v2.yaml): `A7` `pulse_on_s=45, pulse_period_s=90`. | **Resolved** (`A6` breaches & contained; `A7` thermal effect documented) |
| **F-03 (High)** | `A8` holds `-15.1 °C` with small `temp_error`, never reaching `Critical (0.72)`. | [risk_engine.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/risk_engine.py): Added `edge_dwell_ticks` (`±0.5 °C` of safe bounds, `not defrost_on`, `attribution != "NONE"`), calibrated on `seed=101` (`k=3, D_edge=20`). | **Partially Resolved** (feature & unit test pass; `A8` uncontained in 5-seed run due to deadband oscillation) |
| **F-04 (High)** | `response_logs.csv` omitted `scenario_id`, `seed`, `risk_decision_tick`, `triggering_reason`. | [response.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/response.py), [evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py): Full schema exported with guaranteed CSV headers. | **Resolved** |
| **F-05 (Medium)** | `C2` CPU included `OCSVM`, `LOF`, `PhysicsOnly`, and ablation loops. | [evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py): Moved benchmark & ablation to separate timed section (`benchmark_runtimes.csv`). | **Resolved** |
| **F-06 (Medium)** | `A10` did not clear `SET_COMPRESSOR=None` at `end_tick + 1`. | [injector_v2.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/attacks/injector_v2.py): Added `SET_COMPRESSOR=None` reset at `tick == end + 1`. | **Resolved** |
| **F-07 (Low)** | `statistical_tests.csv` omitted `n_zero_difference` and `n_eff`. | [evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py): Computes `n_pairs`, `n_zero_difference`, and `n_eff` independently per test. | **Resolved** |

---

## 3. Files Modified & Created
- **Modified:** [digital_twin.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/simulator/digital_twin.py), [injector_v2.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/attacks/injector_v2.py), [risk_engine.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/risk_engine.py), [response.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/response.py), [evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py), [scenarios_v2.yaml](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/configs/scenarios_v2.yaml), [test_phase8_framework.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/tests/test_phase8_framework.py).
- **Created:** `results/phase8_remediation/*`, [PHASE8_REMEDIATION_REPORT.md](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/PHASE8_REMEDIATION_REPORT.md), [PHASE8_REMEDIATION_EXPERIMENTAL_REPORT.md](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/PHASE8_REMEDIATION_EXPERIMENTAL_REPORT.md), [PHASE8_REMEDIATION_VALIDATION_REPORT.md](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/PHASE8_REMEDIATION_VALIDATION_REPORT.md).
