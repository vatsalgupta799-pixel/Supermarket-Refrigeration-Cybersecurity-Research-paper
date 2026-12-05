# PHASE 8 — Experimental Report

**Protocol:** Train on `S0_normal` (`seed=42`); calibrate thresholds and containment persistence (`persistence_k=3`) on `val_seed=101`; evaluate on 5 held-out seeds (`202, 303, 404, 505, 606`) across 15 scenarios (`S0`–`S9`, `F1`–`F4`). All results are from software-based simulation.

---

## 1. 5-Seed Configuration Comparison (`C0`–`C3`)

| Config | ASR | Event Det. Rate | Mean Latency (s) | Tick F1 | Tick FPR | Violation Duration (s) [95% CI] | Max Temp Dev (°C) [95% CI] | Recovery Time (s) | Availability | CPU Time (s) | Peak RSS (MB) |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| **C0** | 0.7273 | N/A | N/A | N/A | N/A | 1524.8 [1421.0, 1621.1] | 7.946 [7.215, 8.615] | 209.86 | 1.0000 | 1.00 | 240.38 |
| **C1** | 0.3636 | N/A | N/A | N/A | N/A | 547.2 [502.2, 601.8] | 4.429 [3.607, 5.251] | 91.68 | 1.0000 | 1.04 | 250.11 |
| **C2** | 0.3636 | 1.0000 (11/11) | 11.95 | 0.6666 | 0.0586 | 547.2 [502.2, 601.8] | 4.429 [3.607, 5.251] | 91.68 | 1.0000 | 19.07 | 261.15 |
| **C3** | **0.0909** | **1.0000 (11/11)** | 12.31 | 0.3114 | **0.0384** | **67.2 [60.6, 74.6]** | **1.003 [0.921, 1.085]** | **17.84** | **0.9996** | 82.11 | 281.00 |

- **Key Finding (`C2` vs. `C3`):** Risk-adaptive containment in `C3` reduced `ASR` from `0.3636` to `0.0909`, reduced safety violation duration by **87.7%** (`547.2 s -> 67.2 s`), reduced max temperature excursion (`4.429 °C -> 1.003 °C`), and cut recovery time (`91.68 s -> 17.84 s`) while maintaining `99.96%` equipment availability.
- **Note on `C3` Tick Recall (`0.2111`):** Because `C3` terminates attacks early via containment, the remaining ticks in the scheduled attack window return to normal thermal behaviour, lowering tick-level recall despite 100% event detection.

---

## 2. Statistical Hypothesis Tests (Paired Wilcoxon, $n = 75$ Matched Pairs)

| Hypothesis | Comparison | Metric | Mean Diff | Wilcoxon Stat | $p$-value | Cohen's $d$ | Outcome |
|---|---|---|---:|---:|---:|---:|---|
| **H1** | `C0` vs. `C1` | `safety_violation_duration_s` | 65.1733 s | 0.0 | **0.000655** | 0.4574 | **Supported** |
| **H4** | `C2` vs. `C3` | `safety_violation_duration_s` | 32.0000 s | 0.0 | **0.000652** | 0.4828 | **Supported** |
| **H4** | `C2` vs. `C3` | `max_temp_deviation_c` | 0.7618 °C | 0.0 | **0.000652** | 0.4705 | **Supported** |

---

## 3. Detector Benchmarking & Ablation (5 Held-Out Seeds)

| Model / Mode | Precision | Recall | F1-Score | FPR | Event Recall |
|---|---:|---:|---:|---:|---:|
| `LocalOutlierFactor` (`novelty=True`) | 0.7500 | 0.6533 | **0.6983** | 0.0575 | — |
| `OneClassSVM` (`rbf, nu=0.01`) | 0.6972 | 0.6605 | 0.6784 | 0.0758 | — |
| `IsolationForest` (`n_estimators=100`) | 0.7334 | 0.6102 | 0.6662 | 0.0586 | **1.0000 (55/55)** |
| `PhysicsOnly` | **0.8383** | 0.3936 | 0.5357 | **0.0201** | — |
| *Ablation: NetworkOnly* | — | — | — | — | 0.6364 (35/55) |
| *Ablation: ProcessOnly* | — | — | — | — | 0.5273 (29/55) |

---

## 4. Risk-Weight Sensitivity Analysis (`val_seed=101`, `S2b`)
Across all 4 weight profiles (`Default`, `Likelihood+0.10`, `Impact+0.10`, `Criticality+0.10`), `C3` triggered containment identically at `tick=182` with `0 s` safety violation.
