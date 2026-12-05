# 05 — Experimental Design (C0–C3, Attacks A6–A10, Faults F1–F4)

---

## 1. Configuration Mapping & Component Matrix

Original Phase 3–5 results (`Baseline`, `Config_A`, `Config_B`) are preserved unchanged as the Phase 3–5 baseline experiment. Phase 8 evaluates `C0`–`C3` under the extended scenario suite:

| Config | Legacy Mapping | Segmentation + Auth/ACL + Gateway | Hybrid Anomaly Detection | Explainable AI (XAI) | Risk-Adaptive Response |
|---|---|---|---|---|---|
| **C0** | Maps to `Baseline` | Disabled | Disabled | Disabled | Disabled |
| **C1** | Maps to `Config_A` | Enabled | Disabled | Disabled | Disabled |
| **C2** | Maps to `Config_B` | Enabled | Enabled (`IF` / `OCSVM` / `LOF` + Physics) | Disabled (or passive logging) | Disabled |
| **C3** | **New** | Enabled | Enabled | Enabled (SHAP + Physics) | Enabled (Containment & Safe-Mode) |

```mermaid
flowchart LR
    C0["C0: Baseline<br/>(No Controls)"] --> C1["C1: Preventive<br/>(Segmentation, ACL, Gateway)"]
    C1 --> C2["C2: + Hybrid Detection<br/>(Network + Process ML/Physics)"]
    C2 --> C3["C3: + XAI & Risk-Adaptive Response<br/>(SHAP, Risk Score, Containment)"]
```

---

## 2. Proposed Additional Attack Scenarios (A6–A10)

> *Note: A6–A10 and F1–F4 are proposed Phase 8 scenarios, not completed experiments.*

| ID | Threat Objective | Preconditions | Simulation Behaviour | Ground-Truth Labels | Expected Physical Impact | Expected Network Impact | Relevant Detectors | Evaluation Metrics |
|---|---|---|---|---|---|---|---|---|
| **A6** | Gradual sensor drift / stealthy spoofing | Compromised sensor telemetry path | Adds $+0.02^\circ\text{C/s}$ ramp offset to `reported_temp_c` over 250 ticks | `attack_id="A6"`, `is_spoofed=True` | Controller under-cools; `physical_temp_c` breaches `safe_max_c` | Normal telemetry rate | Process Physics Residual, LOF, SHAP | Event/Tick Recall, Latency, Max Temp Dev |
| **A7** | Intermittent malicious setpoint manipulation | Compromised `hmi_local` | Pulses `SET_SETPOINT` to $+4^\circ\text{C}$ for 20s every 60s | `attack_id="A7"`, pulse intervals | Oscillating temperature; delayed safety breach | Periodic `/command` bursts | Process `temp_error`, Network `cmd_rate` | Event Recall, F1, Recovery Time |
| **A8** | Compromised maintenance account | Stolen `remote_maint` credentials | Attempts valid-looking `SET_SETPOINT` within bounds repeatedly at `4 req / 5 s` (just under rate limit) | `attack_id="A8"`, `source_id="remote_maint"` | Shifts zone near upper safe boundary (`-15.1 °C`) | Elevated `remote_maint` command frequency | Network `cmd_rate` + Process `dT_dt` + Risk Engine | Precision, Recall, ASR, Violation Duration |
| **A9** | Combined network + process attack | Compromised `hmi_local` + `remote_maint` | Simultaneous A5 flooding burst (distraction) + A2 setpoint tamper on `frozen_meat` | `attack_id="A9"`, dual window | Rapid `frozen_meat` warming if uncontained | High `msg_rate` + `acl_denials` | Hybrid Fusion (`BOTH`), Risk Prioritization | Incident Attribution (`BOTH`), ASR in C3 |
| **A10** | Low-rate evasion activity | Compromised `remote_maint` | Sends 1 malicious/probe packet every 15s (evades 5s rate limiter) | `attack_id="A10"`, sparse ticks | Minimal direct impact unless paired with setpoint shift | Subtle `inter_arrival_std` & `unique_topics` shift | OCSVM / LOF over longer window (30s) | ROC-AUC, PR-AUC, Event Recall |

---

## 3. Proposed Normal Equipment Fault Scenarios (F1–F4)

Purpose: Evaluate whether detectors and the risk engine falsely classify benign mechanical/sensor faults as cyberattacks (**Fault-Induced FPR**).

| ID | Fault Objective | Preconditions | Simulation Behaviour | Ground-Truth Labels | Expected Physical Impact | Expected Network Impact | Relevant Detectors | Evaluation Metrics |
|---|---|---|---|---|---|---|---|---|
| **F1** | Compressor degradation | Normal operation | `cooling_rate_c_per_s` drops by 40% for 200 ticks | `fault_id="F1"`, `is_attack=False` | Slow warming despite `compressor_on=True` | None | Physics Residual + SHAP (`compressor_on=1` vs `dT_dt`) | Fault FPR, XAI Fault-vs-Attack Separation |
| **F2** | Sensor malfunction (bias/noise) | Normal operation | Sensor noise $\sigma$ increases $5\times$ without command injection | `fault_id="F2"`, `is_attack=False` | Minimal if controller averages or slight chatter | Normal rate | Process `rolling_temp_std_10s` | Fault FPR, Precision |
| **F3** | Abnormal defrost cycle | Normal operation | Scheduled defrost runs $2\times$ longer (`50s`) | `fault_id="F3"`, `is_attack=False` | Temporary warming with `defrost_on=True` | Normal rate | Process `defrost_on` state consistency | Fault FPR |
| **F4** | Sudden refrigeration load change | High store traffic | Ambient temp rises $+4^\circ\text{C}$ + frequent door opens | `fault_id="F4"`, `is_attack=False` | Higher compressor duty cycle (`power_kw` up) | Normal rate | Multivariate Process ML + Ambient feature | Fault FPR, Availability |
