# 09 — Risk Register and Limitations

| ID | Risk / Limitation | Category | Impact | Mitigation in Phase 8 |
|---|---|---|---|---|
| **R1** | Simulated physics omit refrigerant pressure & multi-rack coupling | Validity | High | Document explicitly as a lumped-parameter software digital twin; avoid hardware claims. |
| **R2** | False-positive containment in `C3` reduces equipment availability | Operational | High | Require `Critical` tier ($R \ge 0.80$) + multi-tick persistence before session revocation; measure availability %. |
| **R3** | Faults (`F1` compressor degradation) mimic cyberattacks (`A3` shutdown) | Detection | Medium | Use XAI + `compressor_on` command/power evidence to separate mechanical degradation from malicious `OFF` commands. |
| **R4** | `shap` computational overhead violates 1 Hz real-time budget | Performance | Medium | Run SHAP on-demand only for alerted ticks (not normal ticks) and measure per-tick latency. |
| **R5** | Contamination/threshold overfitting on small normal runs | Statistical | Medium | Separate `seed=42` (train), `seed=101` (calibrate), and 5 held-out seeds (`202`–`606`). |
| **R6** | Overclaiming novelty vs. prior XAI/ICS literature | Academic | High | Ground claims strictly in verified DOIs (`10.3390/network2040035`, `10.1016/j.ifacol.2022.09.550`, `10.1109/ACCESS.2021.3119573`, etc.). |
