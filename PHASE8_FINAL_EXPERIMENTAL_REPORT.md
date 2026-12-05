# PHASE 8 — Final Experimental Report

**Protocol:** Train `S0_normal` (`seed=42`) → Calibrate & Freeze on `val_seed=101` (`persistence_k=3`, `edge_dwell_threshold=20`, `val_spurious=0`, `val_a8_logs=1`) → Held-out Evaluation (`202, 303, 404, 505, 606`; 15 scenarios; `45,000` ticks/config) in `results/phase8_final/`.

---

## 1. 5-Seed Configuration Comparison (`C0`–`C3`)

| Config | ASR | Event Det. Rate | Mean Latency (s) | Tick F1 | Tick FPR | Violation Duration (s) [95% CI] | Max Dev (°C) [95% CI] | Recovery (s) | Availability | Total CPU (s) | Mean Seed CPU (s) | Per-Tick CPU (ms) |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| **C0** | 0.8182 | N/A | N/A | N/A | N/A | 1576.0 [1448.0, 1659.2] | 7.927 [7.184, 8.618] | 226.60 | 1.0000 | 3.7501 | 0.7500 | 0.0833 |
| **C1** | 0.4545 | N/A | N/A | N/A | N/A | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | 3.8749 | 0.7750 | 0.0861 |
| **C2** | 0.4545 | 1.0000 | 17.51 | 0.6378 | 0.0649 | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | 19.7344 | 3.9469 | 0.4385 |
| **C3** | **0.1818** | **1.0000** | 17.87 | 0.3310 | **0.0441** | **249.4 [231.6, 272.4]** | **2.963 [2.587, 3.338]** | **49.32** | **0.9997** | 341.9376 | 68.3875 | 7.5986 |

---

## 2. `A8` & `F3` Before vs. After Remediation

| Metric | Previous (`phase8_remediation`) | Final (`phase8_final`) | Change |
|---|---:|---:|---|
| `A8` Containment Rate (5 seeds) | **0 / 5 (0%)** | **5 / 5 (100%)** | Contained at `ticks 260–285` (`risk_score 0.9100–0.9280`) |
| `A8` Mean Breach Ticks / Seed | 57.4 ticks (`287 / 5`) | 51.2 ticks (`256 / 5`) | Pre-containment excursion only; contained before `tick=285` |
| `F3` Active-Defrost Containment (`tick<=250`) | 1 (`tick=245`) | **0** | Eliminated via `defrost_benign_context` |
| `F3` Post-Defrost Containment (`tick>250`) | 0 | **1** (`tick=253`) | Post-defrost cooling recovery transient (`availability = 0.9997`) |
| `C3` Violation Duration (s) | 255.4 s | **249.4 s** | `-6.0 s` (`-66.5%` vs `C2`'s `744.2 s`) |
| `C3` Per-Tick CPU | 7.9528 ms/tick | **7.5986 ms/tick** | `xai_total_latency_s = 1.0561 s` |

---

## 3. Statistical Tests (`results/phase8_final/statistical_tests.csv`)

| Hypothesis | Comparison | Metric | `n_pairs` | `n_zero_difference` | `n_eff` | Mean Diff | Wilcoxon $W$ | $p$-value | Cohen's $d$ |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **H1** | `C0` vs. `C1` | `safety_violation_duration_s` | 75 | 60 | **15** | 55.4533 s | 0.0 | 0.000655 | 0.4393 |
| **H4** | `C2` vs. `C3` | `safety_violation_duration_s` | 75 | 57 | **18** | 32.9867 s | 1.0 | **0.000232** | 0.4871 |
| **H4** | `C2` vs. `C3` | `max_temp_deviation_c` | 75 | 57 | **18** | 0.7674 °C | 1.0 | **0.000232** | 0.4714 |

*(Note: `n_eff` for `C2 vs C3` increased from `15` to `18` because `A8` in `S7` now shows measurable `C3` improvement across all 5 seeds.)*
