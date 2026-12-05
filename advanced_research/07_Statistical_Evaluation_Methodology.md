# 07 — Statistical Evaluation Methodology and Advanced Metrics

---

## 1. Research Workflow & Zero-Leakage Separation

```mermaid
flowchart TD
    TR["Training Split<br/>S0_normal (seed=42) + Normal Faults F1-F4 (seed=43)"] --> FIT["Fit Unsupervised Models<br/>(IF, OCSVM, LOF) & Physics Residuals"]
    VAL["Validation Split<br/>S0_normal (seed=101)"] --> CAL["Threshold Calibration & Risk-Policy Sensitivity<br/>(Never touches test seeds)"]
    FIT --> CAL
    CAL --> TEST["Held-Out Test Evaluation<br/>5 Independent Seeds: 202, 303, 404, 505, 606<br/>Across C0, C1, C2, C3 & A1-A10, F1-F4"]
    TEST --> STATS["Bootstrap 95% CIs + Paired Wilcoxon Tests + Ablations"]
```

- **Model Training:** `S0_normal` (`seed=42`) + optional normal fault calibration (`seed=43`).
- **Validation & Threshold Calibration:** `S0_normal` (`seed=101`).
- **Risk-Policy Calibration:** Sensitivity sweep over weights $(w_L, w_I, w_E, w_C) \pm 0.10$ on validation runs (`seed=101`), never tuned on held-out test seeds.
- **Held-Out Test Evaluation:** 5 independent seeds (`202, 303, 404, 505, 606`).

---

## 2. Advanced Evaluation Metrics & Limitations

### A. Detection Metrics
- **Tick-Level Precision, Recall, F1, FPR, FNR:** Measured over all simulation ticks. *Limitation:* Penalizes recall on sparse-packet attacks (`A1`, `A2_remote`, `A3`) and penalizes FPR during post-attack cooling recovery.
- **Event-Level Detection Rate & Latency:** $\text{Detected Windows} / \text{Total Attack Windows}$ and $t_{\text{first\_alert}} - t_{\text{attack\_start}}$. *Limitation:* Does not reflect false alarms outside attack windows; must always be paired with tick/window FPR.
- **ROC-AUC & PR-AUC:** Computed over continuous anomaly scores (`decision_function`) across thresholds. *Limitation:* Only applicable to `C2`/`C3` (not `C0`/`C1` where detectors are absent); PR-AUC is preferred under class imbalance.

### B. Cyber-Physical Impact & Resilience Metrics
- **Temperature Safety Violation Duration (s):** Total ticks where `physical_temp_c` is outside `[safe_min_c, safe_max_c]`.
- **Maximum Temperature Deviation (°C):** $\max_t \max(0, T_{\text{phys}}(t) - T_{\text{safe\_max}}, T_{\text{safe\_min}} - T_{\text{phys}}(t))$.
- **Recovery Time (s):** Time from attack end (or containment trigger in `C3`) until `physical_temp_c` re-enters `[safe_min_c, safe_max_c]` and stays within deadband.
- **Equipment Availability (%):** Proportion of normal operational ticks without spurious containment shutdowns.
- **Attack Impact & Response Effectiveness:** Relative reduction in violation duration and `ASR` from `C2` to `C3`.

### C. Computational Performance
- **CPU Usage (s / %)** and **Peak RSS Memory (MB)** via `psutil.Process`, plus **Per-Tick Processing Latency (ms)** and **Throughput (ticks/s)**. *Limitation:* Host Python measurements reflect desktop CPU, not embedded PLC hardware.

### D. Robustness
- Variance across 5 held-out seeds, **Unseen Attack Recall** (`A6`–`A10` without retraining), **Environmental Variation** (diurnal ambient), **Sensor Noise** ($\sigma \times 1, 2, 5$), and **Fault-Induced FPR** (`F1`–`F4`).

---

## 3. Recommended Undergraduate Thesis Statistical Plan
1. Report **mean $\pm$ standard deviation** and **95% bootstrap confidence intervals** (1,000 resamples) across the 5 held-out seeds (`202`–`606`).
2. Use **paired Wilcoxon signed-rank tests** ($\alpha = 0.05$) on matched `(scenario, seed)` pairs for `C0` vs. `C1` (H1), single detector vs. hybrid in `C2` (H2), and `C2` vs. `C3` (H4).
3. Perform **ablation studies** (Network-only vs. Process-only vs. Hybrid; IF vs. OCSVM vs. LOF) and **risk-weight sensitivity analysis** ($\pm 0.10$ perturbations).
