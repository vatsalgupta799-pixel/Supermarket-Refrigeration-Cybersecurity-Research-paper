# 02 — Research Gap Analysis

Each candidate gap (A–H) is evaluated against repository evidence and verified peer-reviewed literature.

---

## Evaluation Matrix

| Gap | Limitation & Repo Evidence | Classification | Address in Phase 8? | Evaluation Method |
|---|---|---|---|---|
| **A. Limited environmental & fault diversity** | `scenarios.yaml` fixes `ambient_temp_c: 22.0` and models no compressor degradation or sensor drift. | **Combined Gap + Engineering:** Fault vs. attack discrimination in ICS/HVAC is an active research problem (IEEE Access 2021, DOI: `10.1109/ACCESS.2021.3119573`). | **Yes** | Introduce diurnal ambient profile + F1–F4 fault scenarios; measure fault FPR. |
| **B. Limited anomaly algorithm benchmarking** | Only `IsolationForest` is implemented (`network_detector.py`, `process_detector.py`). | **Methodological Gap:** Comparing unsupervised/physics-informed models is required to justify model choice. | **Yes** | Benchmark `IsolationForest`, `OneClassSVM`, `LocalOutlierFactor`, and Physics-Residual under identical splits. |
| **C. Limited explainability (XAI)** | Alerts only log opaque scores (`iforest_score=...`) without feature-level attribution. | **Genuine Research Gap:** Operator trust and root-cause isolation in ICS require SHAP/attribution (DOI: `10.1016/j.ifacol.2022.09.550`, `10.3389/frai.2024.1508821`). | **Yes** | Implement SHAP (TreeExplainer / KernelExplainer) + physics-rule evidence; evaluate attribution accuracy against known attack targets. |
| **D. Lack of risk-based prioritization** | `fusion.py` treats all 3 zones and all alerts equally without criticality or impact scoring. | **Genuine Research Gap:** Refrigeration zones differ in spoilage/safety criticality (`frozen_meat` vs. `fresh_produce`); aligns with Khan & Madnick (2022) & NIST SP 800-82r3. | **Yes** | Define transparent risk score (Likelihood × Impact × Exposure × Criticality); run sensitivity analysis. |
| **E. Lack of simulated adaptive response** | `Config_B` is detective-only (`ASR = 0.3333` same as `Config_A`). | **Genuine Research Gap:** Closing the loop from detection to simulated containment is essential for cyber-physical resilience (DOI: `10.3390/electronics14081684`). | **Yes** | Implement `C3` simulated containment (revoke compromised session, safe-mode setpoint fallback); measure ASR reduction. |
| **F. Limited resilience evaluation** | Only `breach_ticks` and `max_physical_temp_c` are logged; no recovery time or availability metrics. | **Genuine Research Gap:** Resilience requires quantifying degradation, recovery time, and equipment availability. | **Yes** | Measure safety violation duration, max deviation, recovery time, and availability across `C0`–`C3`. |
| **G. Limited unseen attack variations** | Only A1–A5 with fixed step changes are tested. | **Genuine Research Gap:** Stealthy drift (`A6`), intermittent (`A7`), and low-rate evasion (`A10`) test generalization beyond obvious step attacks. | **Yes** | Evaluate trained detectors on unseen A6–A10 without retraining on them. |
| **H. Limited statistical uncertainty & robustness** | Phase 4 evaluated only `seed=202` without confidence intervals. | **Methodological Gap:** Single-seed metrics cannot establish statistical significance for an undergraduate thesis. | **Yes** | Multi-seed evaluation (e.g., 5+ held-out seeds), bootstrap 95% CIs, Wilcoxon/paired tests, and ablations. |

---

## Summary of Literature-Supported Novelty Scope
- **[Verified Existing Literature]** Prior studies address chiller/HVAC systems thinking (Khan & Madnick, 2022), OT segmentation guidelines (NIST SP 800-82r3), ICS network detection (Zare et al., 2024), XAI for ICS (IFAC 2022; Frontiers AI 2025), and sensor fault vs. attack discrimination (IEEE Access 2021).
- **[Proposed Enhancement]** Within the scope of a **software-based supermarket refrigeration simulation**, integrating (1) hybrid network + physics-aware detection, (2) SHAP + physics-rule explainability, (3) zone-criticality risk scoring, and (4) simulated adaptive containment with cyber-physical resilience metrics forms a coherent, testable undergraduate thesis contribution. No claim is made of exhaustive novelty across all industrial domains.
