# An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems

**Author:** Vatsal Gupta  
**Affiliation:** Independent Undergraduate Research Project  
**Scope Notice:** Software-Based Digital Twin Simulation Study (Non-Production Prototype)

---

## 1. Abstract
Internet-connected supermarket refrigeration systems integrate operational technology (OT) controllers with Internet of Things (IoT) telemetry and remote maintenance interfaces, exposing temperature-sensitive cold chains to cyber-physical threats. This paper presents the design, implementation, and experimental evaluation of an explainable and risk-adaptive cyber-physical security framework following a closed-loop **Detect → Explain → Prioritize → Adapt → Recover** architecture. Using a deterministic, discrete-time three-zone refrigeration Digital Twin (*Chilled Dairy*, *Frozen Meat*, and *Fresh Produce*) with independent physical ground-truth tracking, we evaluate four configurations: an unprotected Baseline (**C0**), preventive network segmentation, MQTT authentication/ACLs, and gateway enforcement (**C1**), preventive controls plus hybrid network/process anomaly detection (**C2**), and **C2** extended with on-demand Explainable AI (XAI), transparent risk scoring, and simulated safe-mode containment (**C3**). Across five held-out random seeds (`202, 303, 404, 505, 606`; 15 scenarios yielding 55 evaluated attack outcomes and `45,000` ticks per configuration) trained strictly on normal data (`seed=42`) and calibrated on `seed=101`, preventive controls (**C1**) reduced aggregate Attack Success Rate (ASR) from `0.8182` (`45/55`) in **C0** to `0.4545` (`25/55`). Hybrid detection (**C2**) achieved a `1.0000` (`55/55`) event detection rate (`0.6378` tick F1, `0.0649` tick FPR), outperforming network-only (`0.6364` event recall) and process-only (`0.5273` event recall) ablations. Risk-adaptive containment (**C3**) reduced aggregate ASR to `0.1818` (`10/55`, representing pre-containment physical breaches in gradual drift `A6` and oscillating maintenance evasion `A8`, with `A6` triggering post-window safe-mode recovery at `tick=403` (after its attack window ends at tick 400) and `A8` contained at `ticks 260–285` in `5/5` seeds), cut mean safety violation duration by `66.5%` relative to **C2** (`744.2 s` to `249.4 s`, exploratory Wilcoxon $p=0.000232$, $n_{\text{eff}}=18$), lowered maximum temperature deviation (`4.546 °C` to `2.963 °C`), and accelerated recovery (`123.32 s` to `49.32 s`) at `0.9997` availability (`1` post-defrost recovery false containment at `seed=505, tick=253`), with `7.5986 ms/tick` CPU overhead (`341.9376 s` vs. `19.7344 s` in **C2**). All findings derive from a controlled software simulation and do not constitute physical hardware validation.

---

## 2. Keywords
Cyber-physical systems, supermarket refrigeration, operational technology security, MQTT, network segmentation, process-aware anomaly detection, explainable AI, risk-adaptive response.

---

## 3. Introduction
Modern supermarket refrigeration infrastructure relies on networked temperature sensors, compressor and defrost controllers, local human-machine interfaces (HMIs), and remote maintenance gateways to maintain perishable inventory within narrow thermal bounds [1], [2]. While internet connectivity improves fleet visibility, it expands the cyber-physical attack surface to unauthorized access, setpoint tampering, malicious equipment shutdown, sensor spoofing, and command flooding [1], [7].

Unlike enterprise IT systems, OT environments prioritize availability, integrity, and physical safety [2]. A tampered setpoint or disabled compressor can cause rapid thermal excursions, while a spoofed sensor can mask physical warming behind normal telemetry [1], [3], [4]. Moreover, perimeter controls cannot distinguish a legitimate maintenance action from a malicious command sent over compromised authorized credentials.

To investigate these challenges in a reproducible software testbed, this study evaluates an integrated **Detect → Explain → Prioritize → Adapt → Recover** framework across four configurations (**C0**–**C3**), measuring both cybersecurity effectiveness and cyber-physical thermal resilience.

---

## 4. Background and Related Work
Prior research addresses complementary facets of this problem:
- **Chiller & HVAC Cyber-Physical Risk:** Khan and Madnick [1] applied STAMP/STPA-Sec to an industrial chiller plant, showing how access weaknesses and unsafe control actions cause physical hazards, though without benchmarking implemented detection or containment controls. Elnour et al. [7] contributed an HVAC cyber-physical attack dataset (`10.1016/j.dib.2021.107166`), highlighting the need for domain-specific process telemetry alongside network logs.
- **OT Security Architecture:** NIST SP 800-82 Rev. 3 [2] defines OT segmentation (zones and conduits), least-privilege access control, and restricted remote access, informing our preventive **C1** architecture.
- **ICS Anomaly Detection & XAI:** Zare et al. [3] proposed a sequence-to-sequence LSTM autoencoder for Modbus/TCP network anomaly detection, while Hwang and Lee [4] (E-SFD) and Ha et al. [5] demonstrated SHAP-based explainability for distinguishing sensor faults from cyberattacks in ICS.
- **Cyber-Physical Resilience:** Longo et al. [6] synthesized resilience indicators for critical infrastructure, emphasizing recovery time and operational availability alongside detection.

---

## 5. Research Gap and Contributions
Existing studies rarely evaluate preventive OT segmentation, hybrid network-and-physics anomaly detection, feature-level XAI, and risk-adaptive simulated containment together within a unified supermarket-refrigeration testbed. This work contributes:
1. A deterministic, three-zone refrigeration Digital Twin with independent physical ground truth, diurnal ambient variation, and normal equipment faults (`F1`–`F4`).
2. An evaluation with strict train/validation/held-out separation of **C0**–**C3** across 10 attack families (`11` evaluated attack outcomes/seed; `55` total) and 4 normal faults over 5 held-out seeds.
3. Empirical ablation and benchmarking showing `1.0000` hybrid event recall and a `66.5%` reduction in safety violation duration under **C3** containment.

---

## 6. System Architecture and Threat Model
### A. Digital Twin & Communication Architecture
The Digital Twin simulates three zones at $\Delta t = 1\text{ s}$ with diurnal ambient temperature ($22.0 \pm 2.5^\circ\text{C}$): **Chilled Dairy** (setpoint $2.0^\circ\text{C}$, deadband $\pm 0.8^\circ\text{C}$, safe $[0.0, 5.0]^\circ\text{C}$), **Frozen Meat** ($-18.0^\circ\text{C}$, $\pm 1.0^\circ\text{C}$, $[-22.0, -15.0]^\circ\text{C}$), and **Fresh Produce** ($4.0^\circ\text{C}$, $\pm 0.8^\circ\text{C}$, $[1.0, 7.0]^\circ\text{C}$). Thermostat hysteresis reads the closed-loop measured sensor value (`_last_measured_temp_c`), while `physical_temp_c` evolves independently as ground truth.

MQTT messaging (`supermarket/zone/{id}/telemetry` and `/command`) runs over an `InProcessMessageBus` fallback for deterministic batch runs and was independently verified on Dockerized Eclipse Mosquitto 2.0 (`ot_field_net`, `dmz_net`, `remote_it_net`).

### B. Threat Model & `A8` Permission Path
Ten attack families (`A1`–`A10`, with `A2` evaluated as both remote `A2` and compromised local `A2_HMI`, yielding **11 attack outcomes per seed**: `10` thermal outcomes and `1` flooding outcome `A5`, totaling `50` thermal outcomes and `5` flooding outcomes = `55` evaluated attack outcomes across `5` seeds) and four normal equipment faults (`F1`–`F4`) are defined in `configs/scenarios_v2.yaml` (Table II).

**`A8` Execution Path:** Under `ROLE_ACLS` (`src/security/auth.py`) and `acl.conf`, `remote_maint` is restricted to telemetry reads and cannot publish directly to `supermarket/zone/+/command`. However, `A8` submits `SET_SETPOINT = -15.1 °C` via `bus.submit_remote_command()` through `RestrictedRemoteGateway` (`src/security/gateway.py`), where `remote_maint` is an `allowed_source`, `SET_SETPOINT` is an `allowed_cmd_type`, `-15.1 °C` satisfies `[-22.0, -15.0]`, and `4 req / 5 s` stays below the `5 req / 5 s` rate limit. Once validated, the DMZ `gateway` identity forwards the command to `supermarket/zone/frozen_meat/command`.

---

## 7. Proposed Explainable and Risk-Adaptive Framework
The framework integrates four functional components (**Detect → Explain → Prioritize → Adapt → Recover**):
1. **Preventive OT Controls (C1–C3):** Network segmentation, per-role MQTT credentials/ACLs, and `RestrictedRemoteGateway` policy enforcement.
2. **Hybrid Anomaly Detection (C2–C3):** `NetworkAnomalyDetector` (5s causal MQTT sliding window) + `ProcessAwareDetector` (per-zone `temp_error`, `dT_dt`, `power_kw`, `compressor_on`, `defrost_on`, physics residual, 10s rolling std, plus state-consistency rules). We benchmark `IsolationForest`, `OneClassSVM`, `LocalOutlierFactor(novelty=True)`, and `PhysicsOnly`.
3. **On-Demand XAI (C3):** `AlertExplainer` uses `shap.TreeExplainer` for `IsolationForest` on `High`/`Critical` alerts (`1.0561 s` total in the 5-seed study). `permutation_perturbation` for `OneClassSVM`/`LocalOutlierFactor` was unit-tested (`test_xai_explicit_compatibility_for_if_and_ocsvm`) but not executed in the 5-seed held-out evaluation.
4. **Risk-Adaptive Engine & Containment (C3):** `RiskAdaptiveEngine` (`src/security/risk_engine.py`) computes:
   $$R = 0.30 L + 0.30 I + 0.20 E + 0.20 C \in [0, 1]$$
   using the component definitions and exact 6-step sequential evaluation order in Table I (with early return $L=I=E=0.0, R=0.0$ when `attribution == "NONE"`): (1) base $L$, (2) base $I$ and process-rule floor, (3) `defrost_benign_context` check and $L$ cap, (4) `dwell_active` check and $I$/$L$ floors, (5) Exposure $E$ (`if/elif/else`), and (6) Criticality $C$. Risk tiers are `Low` ($<0.35$), `Medium` ($[0.35, 0.55)$), `High` ($[0.55, 0.72)$), and `Critical` ($\ge 0.72$), with a 60-tick boundary-dwell window (`rolling_edge_60s >= 20` within $\pm 0.5^\circ\text{C}$ of safe bounds while `not defrost_on`), a 30-tick anomaly window (`rolling_anom_30s >= 4`), `defrost_benign_context` attenuation, and a 20-tick `critical_window` (`persistence_k = 3`). On `Critical` containment, `SimulatedResponseController` restores baseline setpoints, clears overrides/spoofs, and revokes `hmi_local`/`remote_maint` sessions.

**Table I: Risk-Engine Component Definitions & Calculation Order (`src/security/risk_engine.py`, `attribution != "NONE"`)**
| Step / Component | Symbol | Exact Sequential Formula & Precedence | Range |
|---|---|---|---|
| **1, 3, 4. Likelihood** | $L$ | **(1)** Base: `0.95` (`BOTH`), `0.90` (`PROCESS` with `compressor_state_inconsistent`, `frozen_sensor_std`, or `large_temp_error`), `0.65` (other `PROCESS`), `0.75` (`NETWORK` with `auth_failures` or `acl_or_net_denials`), `0.50` (other `NETWORK`); **(3)** if `defrost_benign_context`: $L = \min(L, 0.55)$; **(4)** if `dwell_active`: $L = \max(L, 0.85)$ | $[0, 1]$ |
| **2, 4. Operational Impact** | $I$ | **(2)** Base: $I = \min(1.0, |\text{temp\_error}| / 6.0)$, then if `frozen_sensor_std` or `compressor_state_inconsistent` in `proc_reason`: $I = \max(I, 0.85)$; **(4)** if `dwell_active`: $I = \max(I, \min(1.0, 0.70 + 0.015 \cdot (\text{rolling\_edge\_60s} - 20)))$ | $[0, 1]$ |
| **5. Exposure** | $E$ | `if/elif/else`: `1.00` (`NETWORK` or `BOTH`); `elif defrost_benign_context`: `0.45`; `elif large_temp_error` in `proc_reason` or `dwell_active`: `0.75`; `else`: `0.55` | $[0, 1]$ |
| **6. Criticality** | $C$ | `ZONE_CRITICALITY.get(zone_id, 0.7)`: `frozen_meat = 1.0`, `chilled_dairy = 0.8`, `fresh_produce = 0.6` | $[0.6, 1.0]$ |

---

## 8. Experimental Methodology & Metric Definitions
### A. Train/Validation/Held-Out Separation Protocol
Models are trained on `S0_normal` (`seed=42`). Decision thresholds, `persistence_k=3`, and `edge_dwell_threshold=20` are calibrated strictly on `val_seed=101` (`S0_normal`, `F1`–`F4`, and `A8` validation replay). Held-out evaluation spans 5 unseen seeds (`202, 303, 404, 505, 606`) × `15` scenarios (`55` total attack outcomes = `50` thermal + `5` flooding `A5`, and `45,000` ticks/configuration).

### B. Formal Metric Definitions
- **Aggregate Attack Success Rate (ASR):** $\text{Successful Outcomes} / 55$ (unitless; `11` attack outcomes/seed × `5` seeds), where the `50` thermal attack outcomes (`A1`–`A4`, `A6`–`A10`) succeed if `breach_ticks > 0` and the `5` flooding outcomes (`A5`) succeed if $>50\%$ of burst packets are accepted.
- **Thermal Physical-Breach ASR:** $\text{Thermal Breaches} / 50$ (`10` thermal outcomes/seed × `5` seeds, excluding `A5`).
- **Containment Applicability:** **C0**–**C2** have no automated containment capability (`N/A`); only **C3** executes `SimulatedResponseController`. `evaluate_phase8.py` does not compute a separate post-containment evasion rate metric, instead recording `breach_ticks > 0` over the full scenario via ASR and logging containment triggers in `response_logs.csv`.
- **Event-Level vs. Tick-Level Detection:** **Event Detection Rate** is $\text{Detected Attack Windows} / 55$ (detector-enabled configs **C2**, **C3** only), counting an attack window `[start_tick, end_tick]` as detected if *any* tick inside `pred_ticks[start_tick - 1 : end_tick]` is `True` (`evaluate_phase8.py`). By contrast, **Tick-Level Precision, Recall, F1, and FPR** are computed across all `45,000` ticks/config (`5` seeds × `15` scenarios × `600` ticks), where tick ground truth marks every tick inside `[start_tick, end_tick]` as `1` regardless of early **C3** containment.
- **Detection Latency:** $t_{\text{first\_alert}} - t_{\text{attack\_start}}$ (s).
- **Safety Violation Duration:** Total ticks where `not in_safe_range` (s).
- **Maximum Temperature Deviation:** Peak excursion outside `[safe_min_c, safe_max_c]` (°C).
- **Recovery Time (`recovery_time_s`):** Evaluated on attack scenarios (`resilience.py`) as `last_unsafe - first_start + 1` (s), where `first_start = min(start_tick)` of the scenario's attacks and `last_unsafe` is the final tick $\ge \text{first\_start}$ at which any zone has `in_safe_range == False` (`0.0` if no unsafe tick occurs on or after `first_start`), so all zones remain inside safe bounds from `last_unsafe + 1` through the end of the `600 s` scenario.
- **Equipment Availability (`equipment_availability`):** Evaluated across all `25` non-attack scenario-seed combinations (`5` non-attack scenarios `S0_normal`, `F1`–`F4` × `5` held-out seeds; `600` ticks/scenario, `15,000` non-attack ticks total) as $\max(0.0, 1 - \text{containment\_ticks} / \text{total\_ticks})$ per scenario and averaged per seed (`evaluate_phase8.py`, `resilience.py`), where `containment_ticks` counts every `containment_triggered == True` tick. Across the `25` combinations in **C3**, `24/25` achieved `1.0000` availability and `1/25` (`F3_abnormal_defrost`, `seed=505`, logged at `tick=253`) recorded `4` `containment_triggered` ticks ($1 - 4/600 = 0.9933$), yielding `0.9987` for `seed=505` ($(4 \times 1.0 + 0.9933)/5$) and `0.9997` 5-seed mean ($(4 \times 1.0 + 0.9987)/5$).
- **CPU Runtime & Per-Tick Overhead:** Total `psutil` user+system CPU (s) and $\text{total\_cpu\_s} / 45000 \times 1000$ (ms/tick).
- **95% Confidence Intervals:** Non-parametric bootstrap (`1,000` resamples, `seed=42`, `2.5th`/`97.5th` percentiles) over the `n=5` held-out seed-level aggregates (`_bootstrap_ci` in `evaluate_phase8.py`).

---

## 9. Experimental Results
Tables II–V present the verified 5-seed results from `results/phase8_final/`, illustrated by Fig. 1 (resilience progression **C0**–**C3**), Fig. 2 (detector benchmarking), and Fig. 3 (representative `A4` thermal spoofing trace).

![Fig. 1: C0 to C3 Resilience](../../results/phase8_final/plots/c0_to_c3_resilience.png)
*Fig. 1. Resilience progression across configurations C0–C3 over five held-out seeds (`results/phase8_final/plots/c0_to_c3_resilience.png`).*

![Fig. 2: Detector Benchmarking](../../results/phase8_final/plots/detector_benchmark.png)
*Fig. 2. Detector benchmarking (F1-score and FPR) across Isolation Forest, Local Outlier Factor, One-Class SVM, and PhysicsOnly over five held-out seeds (`results/phase8_final/plots/detector_benchmark.png`).*

![Fig. 3: Thermal Spoofing Trace](../../paper/figures/thermal_spoofing_example.png)
*Fig. 3. Representative thermal spoofing trace (`A4`, Frozen Meat) showing physical ground truth diverging above `-15.0 °C` while reported telemetry remains flatlined at `-18.0 °C` (`paper/figures/thermal_spoofing_example.png`).*

**Table II: Attack Families (`A1`–`A10`) and Equipment Faults (`F1`–`F4`) (`configs/scenarios_v2.yaml`)**
| Scenario | ID | Target Zone | Mechanism | `C0` Success | `C1`/`C2` Success | `C3` Success |
|---|---|---|---|---|---|---|
| `S1_unauth_cmd` | `A1` | Chilled Dairy | Unauth MQTT access/publish | `0/5` | `0/5` | `0/5` |
| `S1_unauth_cmd` | `A3` | Frozen Meat | Unauth Comp OFF + Defrost | `5/5` | `0/5` | `0/5` |
| `S2_setpoint_tamper` | `A2` | Frozen Meat | Remote `+6.0 °C` setpoint | `5/5` | `0/5` | `0/5` |
| `S2b_compromised_cred` | `A2_HMI` | Frozen Meat | Compromised `hmi_local` `+6.0 °C` | `5/5` | `5/5` | `0/5` |
| `S3_sensor_spoof` | `A4` | Frozen Meat | Flatline `-18.0 °C` + Comp OFF | `5/5` | `5/5` | `0/5` |
| `S4_flooding` | `A5` | Fresh Produce | `50 msg/s` MQTT flood | `5/5` | `0/5` | `0/5` |
| `S5_gradual_drift` | `A6` | Frozen Meat | `-0.025 °C/s` closed-loop drift | `5/5` | `5/5` | `5/5`* |
| `S6_intermittent_sp` | `A7` | Frozen Meat | `45s`/`90s` `+4.0 °C` pulses | `0/5` | `0/5` | `0/5` |
| `S7_maint_evasion` | `A8` | Frozen Meat | `remote_maint` `-15.1 °C` (`4 req/5s`) | `5/5` | `5/5` | `5/5`* |
| `S8_combined_attack` | `A9` | Produce+Frozen | `A5` flood + `A2_HMI` tamper | `5/5` | `5/5` | `0/5` |
| `S9_low_rate_evasion` | `A10` | Chilled Dairy | Unauth probe every 15 ticks | `5/5` | `0/5` | `0/5` |
| `F1`–`F4` | `F1`–`F4` | Dairy / Produce | Faults (degrad., noise, defrost, load) | N/A | N/A | `1` FP (`F3`, tick `253`) |

*\*In **C3**, `A6` (`tick=403`, after the `[150, 400]` attack window) and `A8` (`ticks 260–285`) triggered `SIMULATED_SAFE_MODE_CONTAINMENT` in `5/5` seeds; `5/5` reflects pre-containment physical breaches (`breach_ticks > 0`), and `evaluate_phase8.py` does not compute a separate post-containment evasion rate (**C0**–**C2** lack containment capability: N/A).*

**Table III: Audited Configuration Comparison (`C0`–**`C3`**, 5 Held-Out Seeds)**
| Config | Agg. ASR | Thermal ASR | Flood (`A5`) | Event Det. | Tick F1 | Tick FPR | Violation (s) [95% CI] | Max Dev (°C) [95% CI] | Rec. (s) | Avail. | CPU (s) | ms/tick |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| **C0** | 0.8182 | 0.8000 | 5/5 | N/A | N/A | N/A | 1576.0 [1448.0, 1659.2] | 7.927 [7.184, 8.618] | 226.60 | 1.0000 | 3.7501 | 0.0833 |
| **C1** | 0.4545 | 0.5000 | 0/5 | N/A | N/A | N/A | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | 3.8749 | 0.0861 |
| **C2** | 0.4545 | 0.5000 | 0/5 | 1.0000 | 0.6378 | 0.0649 | 744.2 [684.2, 789.8] | 4.546 [3.719, 5.374] | 123.32 | 1.0000 | 19.7344 | 0.4385 |
| **C3** | **0.1818** | **0.2000** | 0/5 | **1.0000** | 0.3310 | **0.0441** | **249.4 [231.6, 272.4]** | **2.963 [2.587, 3.338]** | **49.32** | **0.9997** | 341.9376 | 7.5986 |

**Table IV: Detector Benchmarking & Ablation (5 Held-Out Seeds)**
| Model / Ablation Mode | Precision | Recall | F1-Score | FPR | Event Recall | Runtime (75 runs) |
|---|---:|---:|---:|---:|---:|---:|
| `LocalOutlierFactor` (`novelty=True`) | 0.7081 | 0.5923 | **0.6450** | 0.0671 | — | 16.2656 s |
| `IsolationForest` (`n_estimators=100`) | 0.7103 | 0.5785 | 0.6377 | 0.0649 | — | 16.7344 s |

*Note: Event recall (55/55) is for the hybrid C2 detector pipeline (network + process), using Isolation Forest as its ML component; it is not standalone Isolation Forest event recall.*
| `OneClassSVM` (`rbf, nu=0.01`) | 0.6575 | 0.5980 | 0.6263 | 0.0857 | — | 15.7656 s |
| `PhysicsOnly` | **0.7790** | 0.3684 | 0.5002 | **0.0287** | — | 5.2188 s |
| *Ablation: NetworkOnly / ProcessOnly* | — | — | — | — | 0.6364 / 0.5273 | 16.5781 s |

---

## 10. Statistical Evaluation
Paired Wilcoxon signed-rank tests (Table V) over `n=75` `(scenario, seed)` pairs provide **exploratory within-suite evidence** (not confirmatory population-level proof, as only `5` independent seeds exist across `15` fixed scenario structures).

**Table V: Exploratory Paired Wilcoxon Signed-Rank Tests (`results/phase8_final/statistical_tests.csv`)**
| Hypothesis | Comparison | Metric | `n_pairs` | `n_zero` | `n_eff` | Mean Diff | Wilcoxon $W$ | $p$-value | Cohen's $d$ |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **H1** | `C0` vs. `C1` | `safety_violation_duration_s` | 75 | 60 | 15 | 55.4533 s | 0.0 | 0.000655 | 0.4393 |
| **H4** | `C2` vs. `C3` | `safety_violation_duration_s` | 75 | 57 | 18 | 32.9867 s | 1.0 | 0.000232 | 0.4871 |
| **H4** | `C2` vs. `C3` | `max_temp_deviation_c` | 75 | 57 | 18 | 0.7674 °C | 1.0 | 0.000232 | 0.4714 |

---

## 11. Discussion
Preventive controls (**C1**) blocked unauthorized remote commands (`A3`, `5/5 -> 0/5`), remote out-of-bounds setpoint tampering (`A2`, `5/5 -> 0/5`), MQTT flooding (`A5`, `5/5 -> 0/5`), and low-rate probing (`A10`, `5/5 -> 0/5`), reducing aggregate ASR (`0.8182 -> 0.4545`); `A1` produced `0/5` physical breaches in both **C0** and **C1**, whereas compromised authorized local HMI tampering (`A2_HMI`) remained successful in **C1** and **C2** (`5/5`) until **C3** containment (`0/5`). Hybrid detection (**C2**) achieved `1.0000` event recall, and **C3** containment reduced safety violation duration by `66.5%` (`744.2 s -> 249.4 s`), triggering containment in `5/5` seeds for both `A6` and `A8` (whereas **C0**–**C2** have no containment capability).

Why is **C3** event detection `1.0000` while tick F1 is `0.3310`? In `evaluate_phase8.py`, tick ground truth marks every tick inside `[start_tick, end_tick]` as `1`. Once **C3** triggers containment early in the window, the plant returns to normal setpoint operation and compromised sessions are revoked, so the remaining `100–190` ticks of the scheduled window produce `pred=False`, lowering tick recall (`0.5785 -> 0.2301`) and tick F1 (`0.6378 -> 0.3310`) despite successful early containment. For `A6` (`S5_gradual_drift`, attack window `[150, 400]`), closed-loop sensor drift masks warming during `[150, 400]`; once the attack window ends at `tick=400`, `reported_temp_c` snaps to `physical_temp_c`, exposing `large_temp_error = 5.10–6.32 °C` (`risk_score = 0.8749–0.9200`, `Critical`) across `ticks 401–403` and triggering containment at `tick=403` (`persistence_k = 3`) in `5/5` seeds (`response_logs.csv`, `risk_decisions.csv`). Meanwhile, **C3**'s `17.3x` CPU ratio (`7.5986 ms/tick` vs. `0.4385 ms/tick` in **C2**) stems from `180,000` per-tick single-row `sklearn` `decision_function()` calls rather than XAI (`1.0561 s` total).

---

## 12. Limitations and Threats to Validity
1. **Pre-Containment Breaches:** `A6` (`103–135` ticks) and `A8` (`31–65` ticks) breach safe limits before containment triggers (`C3` aggregate ASR `0.1818`).
2. **Post-Defrost False Containment:** One false containment occurred at `seed=505, tick=253` during post-defrost cooling recovery (`availability = 0.9997`).
3. **Statistical Power:** Only `5` independent seeds (`n_eff = 15–18`) were evaluated.
4. **Runtime Overhead:** **C3** requires `~17.3x` **C2** CPU due to unbatched per-tick scoring.
5. **XAI Scope:** `permutation_perturbation` for `OCSVM`/`LOF` was unit-tested only; 5-seed **C3** evaluated `shap.TreeExplainer` for `IsolationForest`.
6. **Simulation Scope:** The lumped-parameter 1 Hz Digital Twin omits refrigerant pressure and food thermal mass; no physical refrigeration hardware or live supermarket ICS validation was performed.

---

## 13. Conclusion and Future Work
The **Detect → Explain → Prioritize → Adapt → Recover** framework reduces safety violation duration by `66.5%` (`C2 -> C3`) with 100% event detection across 55 evaluated attack outcomes and `5/5` `A8` containment in a reproducible software testbed. Future work includes setpoint-dwell tracking, cooling-verified post-defrost recovery gating, vectorized online scoring, 20–30 seed evaluations, and hardware-in-the-loop validation.

---

## 14. References
[1] S. Khan and S. E. Madnick, "Protecting Chiller Systems from Cyberattack Using a Systems Thinking Approach," *Network*, vol. 2, no. 4, pp. 606–627, Nov. 2022, doi: `10.3390/network2040035`.  
[2] K. Stouffer *et al.*, *Guide to Operational Technology (OT) Security*, NIST Special Publication 800-82 Rev. 3, National Institute of Standards and Technology, Sep. 2023, doi: `10.6028/NIST.SP.800-82r3`.  
[3] F. Zare, P. Mahmoudi-Nasr, and R. Yousefpour, "A Real-Time Network Based Anomaly Detection in Industrial Control Systems," *International Journal of Critical Infrastructure Protection*, vol. 45, art. 100676, Apr. 2024, doi: `10.1016/j.ijcip.2024.100676`.  
[4] C. Hwang and T. Lee, "E-SFD: Explainable Sensor Fault Detection in the ICS Anomaly Detection System," *IEEE Access*, vol. 9, pp. 140470–140486, 2021, doi: `10.1109/ACCESS.2021.3119573`.  
[5] D. T. Ha, N. X. Hoang, N. V. Hoang, N. H. Du, T. T. Huong, and K. P. Tran, "Explainable Anomaly Detection for Industrial Control System Cybersecurity," *IFAC-PapersOnLine*, vol. 55, no. 10, pp. 1183–1188, 2022, doi: `10.1016/j.ifacol.2022.09.550`.  
[6] A. Longo, A. A. Ardebili, A. Lazari, and A. Ficarella, "Cyber–Physical Resilience: Evolution of Concept, Indicators, and Legal Frameworks," *Electronics*, vol. 14, no. 8, art. 1684, 2025, doi: `10.3390/electronics14081684`.  
[7] M. Elnour, N. Meskin, K. Khan, and R. Jain, "HVAC System Attack Detection Dataset," *Data in Brief*, 2021, doi: `10.1016/j.dib.2021.107166`.
