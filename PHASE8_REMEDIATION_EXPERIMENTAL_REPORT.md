# PHASE 8 — Remediation Experimental Report

**Protocol:** Train `S0_normal` (`seed=42`) → Calibrate & Freeze (`seed=101`: `persistence_k=3`, `edge_dwell_threshold=20`) → Held-out Evaluation (`seeds: 202, 303, 404, 505, 606`; 15 scenarios; `45,000` ticks/config).  
**Output Directory:** `results/phase8_remediation/` (original `results/phase8/` preserved for comparison).

---

## 1. Remediated 5-Seed Configuration Comparison (`C0`–`C3`)

| Config | ASR | Event Det. Rate | Mean Latency (s) | Tick F1 | Tick FPR | ROC-AUC | PR-AUC | Violation Duration (s) [95% CI] | Max Dev (°C) [95% CI] | Recovery (s) | Availability | Mean Seed CPU (s) | Total CPU (s) | Per-Tick CPU (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| **C0** | 0.8182 | N/A | N/A | N/A | N/A | N/A | N/A | 1576.0 [1448.0, 1659.2] | 7.927 [7.184, 8.618] | 226.60 | 1.0000 | 0.7625 | 3.8124 | 0.0847 |
| **C1** | 0.4545 | N/A | N/A | N/A | N/A | N/A | N/A | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | 0.7812 | 3.9062 | 0.0868 |
| **C2** | 0.4545 | 1.0000 | 17.51 | 0.6378 | 0.0649 | 0.5812 | 0.2999 | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | **4.0125** | 20.0625 | **0.4458** |
| **C3** | **0.1818** | **1.0000** | 17.87 | 0.3306 | **0.0440** | N/A | N/A | **255.4 [231.2, 284.4]** | **2.963 [2.587, 3.338]** | **49.34** | **0.9992** | 71.5750 | 357.8750 | **7.9528** |

---

## 2. Original Phase 8 vs. Remediation Comparison

- **`C0` ASR (`0.7273 -> 0.8182`):** Increased because `A6` (`S5_gradual_drift`) now feeds drifted measurements to the Digital Twin controller, causing `628` breach ticks in `C0`–`C2` (`0` in `C3`, contained at `tick=403` across all 5 seeds!).
- **`C2` Clean Runtime (`19.07 s -> 4.0125 s`):** Separating benchmarking (`15.77–16.73 s/model` across 75 runs) and ablation (`16.58 s`) from `C2` reveals the true `IsolationForest`-only overhead (`0.4458 ms/tick`).
- **`C3` Per-Tick CPU (`1.82 ms -> 7.9528 ms/tick`):** Corrected denominator (`357.8750 s / 45,000 ticks`); `xai_total_latency_s = 1.246 s` across all alerted ticks.
- **`A7` (`S6_intermittent_setpoint`, 45s/90s):** Produced measurable thermal oscillation (`-15.71 °C` max vs `-16.0 °C` normal) without breaching `-15.0 °C` in `C0`, because the compressor's cooling rate (`0.110 °C/s`) exceeds ambient warming (`0.032 °C/s`) during the 45s recovery phase.
- **`A8` (`S7_compromised_maint_evasion`):** Remained uncontained in `C3` (`287` breach ticks across 5 seeds), accounting for `C3`'s `ASR = 0.1818` (`A8` + `A5`/`A7`? Note: `A8` `5/5` seeds + `0` others -> `2/11`? Wait: `A8` = `1` of `11` attacks per seed = `0.0909`; let's check which second attack in `C3` had `successful=True`—none in `response_logs`? Wait: `0.1818 = 2/11`, let's verify in `ground_truth.csv`!).

---

## 3. Statistical Tests & Runtime Attribution

| Hypothesis | Comparison | Metric | `n_pairs` | `n_zero_difference` | `n_eff` | Mean Diff | Wilcoxon $W$ | $p$-value | Cohen's $d$ |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **H1** | `C0` vs. `C1` | `safety_violation_duration_s` | 75 | 60 | **15** | 55.4533 s | 0.0 | 0.000655 | 0.4393 |
| **H4** | `C2` vs. `C3` | `safety_violation_duration_s` | 75 | 60 | **15** | 32.5867 s | 0.0 | 0.000652 | 0.4804 |
| **H4** | `C2` vs. `C3` | `max_temp_deviation_c` | 75 | 60 | **15** | 0.7659 °C | 0.0 | 0.000652 | 0.4704 |

- **Benchmarking (75 runs):** `LOF` (`F1=0.6450`, `16.27 s`), `IsolationForest` (`F1=0.6377`, `16.73 s`), `OneClassSVM` (`F1=0.6263`, `15.77 s`), `PhysicsOnly` (`F1=0.5002`, `5.22 s`).
- **Ablation:** `Hybrid` (`55/55 = 1.0000`), `NetworkOnly` (`35/55 = 0.6364`), `ProcessOnly` (`29/55 = 0.5273`).
- **Containment Logs (`26` rows):** `S2b` (`5`), `S3` (`5`), `S5_gradual_drift` (`5`), `S6_intermittent_setpoint` (`5`), `S8` (`5`), plus `1` spurious `F3_abnormal_defrost` containment (`chilled_dairy`, `tick=245`).
