# 03 — Proposed Advanced Research Contribution

## Proposed Thesis Title
**An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems**

---

## How the Seven Components Form One Coherent Contribution

Rather than seven disconnected software features, the framework forms a closed-loop **Detect → Explain → Prioritize → Adapt → Recover** cyber-physical defense pipeline:

1. **Network-Level Cybersecurity (Layer 2):** Enforces NIST SP 800-82 Rev. 3 preventive boundaries (segmentation, role ACLs, restricted gateway) to eliminate low-skill remote attacks (`A1`, `A2_remote`, `A3`, `A5`).
2. **Refrigeration-Process Monitoring (Layer 1):** Tracks zone temperatures, compressor/defrost states, ambient loads, and equipment faults (`F1`–`F4`), preserving independent physical ground truth.
3. **Hybrid Anomaly Detection (Layer 3):** Benchmarks and fuses network traffic models with physics-residual + ML process detectors so stealthy attacks that bypass Layer 2 (`S2b` compromised credentials, `S3` sensor spoofing, `A6`–`A10`) are caught without confusing normal faults (`F1`–`F4`) for cyberattacks.
4. **Explainable AI (Layer 4):** Translates raw anomaly scores into human-readable feature attributions (SHAP values + physics-residual evidence) so an operator or automated policy engine knows *which zone, sensor, or traffic feature* triggered the alert and whether it resembles a fault or an attack.
5. **Risk-Based Incident Prioritization (Layer 5):** Computes a transparent risk score combining detection confidence, exposure, operational impact, and zone criticality (e.g., `frozen_meat` food-safety loss > `fresh_produce`), preventing alert fatigue.
6. **Simulated Adaptive Response (Layer 6):** Maps high-risk incidents to safe, simulated containment actions (e.g., revoking a compromised `hmi_local` session, switching to local safe-mode hysteresis control, ignoring spoofed telemetry) — reducing Attack Success Rate (`ASR`) below `Config_A`/`Config_B`.
7. **Cyber-Physical Resilience Measurement:** Quantifies the end-to-end physical benefit of the closed loop using safety violation duration, maximum temperature deviation, recovery time, and equipment availability across configurations `C0`–`C3`.

---

## Summary Diagram

```mermaid
flowchart LR
    L2["1. Network Security<br/>(Segmentation, ACL, Gateway)"] --> L3["3. Hybrid Detection<br/>(Network + Process ML + Physics)"]
    L1["2. Process & Fault Twin<br/>(3 Zones, Noise, Drift, F1-F4)"] --> L3
    L3 --> L4["4. Explainable AI<br/>(SHAP + Physics Evidence)"]
    L4 --> L5["5. Risk-Adaptive Engine<br/>(Criticality x Impact x Likelihood)"]
    L5 --> L6["6. Simulated Response<br/>(Session Revoke, Safe-Mode Fallback)"]
    L6 --> RES["7. Resilience Metrics<br/>(ASR, Violation Duration, Recovery Time)"]
```
