# 06 — Updated Research Questions and Hypotheses

---

## Research Questions (RQ1–RQ5)

- **RQ1:** How can network-level and process-level security controls protect internet-connected supermarket refrigeration systems against cyber threats?
- **RQ2:** Does combining network and physical-process anomaly detection improve detection performance compared with individual detection approaches?
- **RQ3:** Can explainable AI provide useful evidence for identifying and interpreting cyber-physical anomalies?
- **RQ4:** Can risk-adaptive simulated security responses reduce the operational impact of cyberattacks?
- **RQ5:** How robust and computationally efficient is the proposed framework under changing operating conditions, unseen attacks, and equipment faults?

---

## Hypotheses, Test Procedures & Falsification Criteria

| Hypothesis | Statement | Experimental Test | Evidence Supporting | Evidence Rejecting |
|---|---|---|---|---|
| **H1** | Preventive network controls reduce unauthorized control activity. | Compare `C0` vs. `C1` on `A1`, `A2_remote`, `A3`, `A5` across 5 seeds. | `C1` achieves statistically significant reduction in accepted unauthorized commands and `ASR` vs. `C0`. | `C1` fails to reduce accepted commands or `ASR` relative to `C0`. |
| **H2** | Hybrid network and process monitoring improves detection compared with individual detectors. | Ablation in `C2`: Network-only vs. Process-only vs. Hybrid Fusion across `A1`–`A10`. | Hybrid achieves higher `Event Recall` and `F1-score` than either single detector alone (e.g., catches both `A5` and `S2b`/`A4`/`A6`). | Hybrid performs no better than or worse than the best single detector. |
| **H3** | Explainability provides useful feature-level evidence for security incidents. | Evaluate SHAP top-$k$ features + physics rules against known injected attack targets (`A2`→`temp_error`/`setpoint`, `A4`/`A6`→`rolling_std`/`physics_residual`, `A5`→`msg_rate`). | Top-3 attributed features match the ground-truth compromised variable/channel in $\ge 80\%$ of detected incidents. | Attributed features are random or contradict the known attack mechanism. |
| **H4** | Risk-adaptive responses reduce simulated cyber-physical impact. | Compare `C2` (detective-only) vs. `C3` (risk-adaptive containment) on `S2b`, `A4`, `A6`–`A9` across 5 seeds. | `C3` significantly reduces `ASR`, `safety_violation_duration_s`, and `max_temp_deviation_c` vs. `C2`. | `C3` fails to reduce physical impact or causes severe availability loss due to false-positive containment. |
| **H5** | The proposed framework achieves measurable security and resilience benefits with acceptable computational overhead. | Measure `CPU time`, `peak RSS`, `per-tick latency`, and `fault FPR` (`F1`–`F4`) in `C3` vs. `C0`/`C1`/`C2`. | Per-tick inference latency stays well below the 1.0 s control interval (e.g., `< 50 ms/tick`) with manageable RAM overhead. | Inference latency approaches/exceeds 1.0 s or fault FPR causes frequent spurious shutdowns. |
