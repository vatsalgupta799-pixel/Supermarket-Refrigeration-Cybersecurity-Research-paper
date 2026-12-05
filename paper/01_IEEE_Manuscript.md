# Simulation-Based Design and Experimental Evaluation of a Risk-Based Cybersecurity Framework for Internet-Connected Supermarket Refrigeration Systems

**Author:** Vatsal Gupta  
**Affiliation:** Independent / Academic Research Project  
**Manuscript Status:** Draft Research Manuscript (Software-Based Simulation Study — Not Peer-Reviewed or Production-Deployed)

---

## Abstract
Internet-connected supermarket refrigeration systems increasingly combine operational technology (OT) controllers with Internet of Things (IoT) telemetry and remote maintenance interfaces, expanding their exposure to cyber-physical threats. This study presents the simulation-based design and experimental evaluation of a risk-based cybersecurity framework integrating network segmentation, role-based MQTT authentication and access control lists (ACLs), restricted remote-access gateway enforcement, and dual-layer (network-based and process-aware) anomaly detection. Using a deterministic, discrete-time three-zone refrigeration simulator (*Chilled Dairy*, *Frozen Meat*, and *Fresh Produce*) with independent physical ground-truth tracking, we evaluate three configurations—an unprotected **Baseline**, a preventive **Configuration A** (segmentation, ACLs, and gateway), and an integrated **Configuration B** (Configuration A plus network and process-aware `IsolationForest` and physics-residual detectors)—across five controlled attack classes (A1–A5) under a strict zero-leakage train/calibration/held-out split (`seed=42/101/202`). In held-out experiments, Configuration A reduced the Attack Success Rate (ASR) from `0.8333` (5/6 attacks) in Baseline to `0.3333` (2/6 attacks) by blocking unauthorized MQTT access, remote compressor/defrost manipulation, out-of-bounds remote setpoint changes, and command flooding. However, compromised authorized credentials (`S2b`) and local sensor spoofing (`S3`) bypassed preventive network controls alone. Configuration B detected all 6/6 attack events (`1.0000` event detection rate) with `0.0 s` mean event detection latency, attributing network-layer attacks (`A1`, `A2_remote`, `A3`, `A5`) to `NETWORK` and stealthy credential/spoofing attacks (`S2b`, `S3`) to `PROCESS`. At the tick level (`3,600` ticks), Configuration B achieved `0.6944` precision, `0.6559` recall, `0.6746` F1-score, and `0.0793` false-positive rate (`224/2,824` negative ticks, of which `124` occurred during post-attack thermal recovery transients), with measured CPU time increasing from `0.3524 s` (Config A) to `2.1549 s` (Config B) and peak RSS memory increasing by `3.36 MB` (`200.04 MB` to `203.40 MB`). All findings represent controlled software simulation outcomes rather than validation on physical refrigeration equipment.

## Index Terms
Cyber-physical systems, industrial control systems, operational technology, MQTT security, network segmentation, process-aware anomaly detection, supermarket refrigeration.

---

## 1. Introduction
Commercial supermarket refrigeration infrastructure relies on networked temperature sensors, compressor and defrost controllers, human-machine interfaces (HMIs), and remote maintenance gateways to preserve perishable goods within narrow thermal bounds. While internet connectivity improves operational visibility, it introduces pathways for unauthorized access, setpoint tampering, malicious equipment control, and sensor spoofing.

In operational technology (OT) environments, cybersecurity incidents can propagate directly into physical consequences such as temperature excursions and food spoilage [1], [2]. Standard IT perimeter controls alone do not verify whether an authenticated control action or reported sensor reading is physically consistent with refrigeration thermodynamics [3]. This paper investigates how combining NIST-aligned network segmentation and access controls with network-based and process-aware anomaly detection performs in a reproducible software testbed.

## 2. Background and Related Work
Three foundational works inform this study:
1. **Khan and Madnick (2022) [1]** applied the Systems-Theoretic Accident Model and Processes (STAMP) and STPA-Sec framework to an industrial chiller plant, demonstrating that inadequate access restrictions and unsafe control actions can induce physical equipment hazards. Their work motivates modelling physical consequences alongside digital security events, though it does not experimentally benchmark implemented network and detection controls.
2. **NIST SP 800-82 Rev. 3 (2023) [2]** provides authoritative OT security guidance, emphasizing availability, integrity, and safety, network segmentation into zones and conduits, least-privilege access control, and justified, monitored remote access. It informs our preventive Configuration A architecture.
3. **Zare et al. (2024) [3]** proposed a sequence-to-sequence LSTM autoencoder with attention for network-based anomaly detection in Modbus/TCP SCADA systems. Importantly, network-only inspection cannot independently verify whether a protocol-valid command or sensor stream violates physical process behaviour—motivating our dual-layer Configuration B design.

## 3. System Model and Threat Model
### A. System Model
The simulated plant models three supermarket zones at $\Delta t = 1\text{ s}$ (`ambient_temp_c = 22.0 °C`):
- **Chilled Dairy:** setpoint $2.0^\circ\text{C}$, deadband $\pm 0.8^\circ\text{C}$, safe range $[0.0, 5.0]^\circ\text{C}$.
- **Frozen Meat:** setpoint $-18.0^\circ\text{C}$, deadband $\pm 1.0^\circ\text{C}$, safe range $[-22.0, -15.0]^\circ\text{C}$.
- **Fresh Produce:** setpoint $4.0^\circ\text{C}$, deadband $\pm 0.8^\circ\text{C}$, safe range $[1.0, 7.0]^\circ\text{C}$.

Each zone maintains a strict separation between trusted physical ground truth (`physical_temp_c`) and reported sensor telemetry (`reported_temp_c`). Scheduled defrost cycles and seeded stochastic door-open disturbances are included in normal operation (`S0_normal`).

### B. Threat Model (A1–A5)
Five controlled attack classes are modelled within the isolated testbed:
- **A1 (Unauthorised MQTT Access):** Anonymous/rogue client attempts to connect and publish commands (`S1_unauth_cmd`).
- **A2 (Setpoint Manipulation):** Raising *Frozen Meat* setpoint from $-18.0^\circ\text{C}$ to $+6.0^\circ\text{C}$ via either remote maintenance (`S2_setpoint_tamper`) or compromised authorized `hmi_local` credentials (`S2b_compromised_cred_tamper`).
- **A3 (Malicious Equipment Control):** Forced compressor shutdown (`SET_COMPRESSOR=False`) and repeated defrost triggers (`S1_unauth_cmd`).
- **A4 (Sensor Spoofing):** Freezing reported telemetry at $-18.0^\circ\text{C}$ while disabling the compressor so `physical_temp_c` drifts above $-15.0^\circ\text{C}$ (`S3_sensor_spoof`).
- **A5 (MQTT Command Flooding):** High-rate `50 msg/s` command burst targeting *Fresh Produce* (`S4_flooding`).

## 4. Proposed Cybersecurity Framework
The framework layers preventive and detective controls:
1. **Network Segmentation & Gateway:** Docker Compose isolates `ot_field_net` (`internal: true`), `dmz_net`, and `remote_it_net` (`internal: true`), with no host port exposed on `mosquitto-secure`. Remote commands must traverse `RestrictedRemoteGateway`, which enforces source allowlisting (`remote_maint`), command allowlisting (`SET_SETPOINT` only), per-zone safe setpoint bounds, and sliding-window rate limiting (`5 req / 5 s`).
2. **Authentication & Topic ACLs:** Role-based credentials and Mosquitto ACLs restrict `sensor_*` to telemetry writes, `remote_maint` to telemetry reads, and `controller` to command reads and telemetry/audit writes.
3. **Network Anomaly Detector:** A causal 5-second sliding-window `IsolationForest` over `msg_rate`, `cmd_rate`, `unique_topics`, `inter_arrival_mean`, `inter_arrival_std`, `auth_failures`, `acl_denials`, and `payload_bytes_mean`, paired with explicit auth/ACL denial triggers.
4. **Process-Aware Detector:** Strictly causal over `reported_temp_c` and equipment states (never reading `physical_temp_c` or attack labels), combining per-zone `IsolationForest` with thermal physics residuals, 10-second rolling sensor standard deviation (detecting frozen spoofs), setpoint-error bounds, and compressor-state consistency checks.
5. **Detection Fusion:** Attributes anomalous ticks as `NETWORK`, `PROCESS`, or `BOTH` and correlates nearby alerts (`gap <= 5` ticks) into deduplicated incidents.

## 5. Research Methodology and Experimental Design
Three configurations are compared under identical seeds and 600-second scenario schedules:
- **Baseline:** Flat network, anonymous MQTT allowed, no gateway, no anomaly detection.
- **Configuration A:** Network segmentation, authentication/ACLs, and `RestrictedRemoteGateway`.
- **Configuration B:** Configuration A plus network and process-aware anomaly detection.

To prevent data leakage, detectors are trained exclusively on `S0_normal` (`seed=42`), thresholds are calibrated on `S0_normal` (`seed=101`), and all metrics are evaluated on held-out `seed=202` across all six scenarios (`3,600` ticks per configuration).

## 6. Experimental Implementation
The prototype is implemented in Python `3.13.7` using `numpy` (`2.3.3`), `pandas` (`2.3.2`), `scikit-learn` (`1.7.2`), `paho-mqtt` (`2.2.0`), `psutil` (`7.2.2`), `matplotlib` (`3.10.7`), `streamlit` (`1.68.0`), and `pytest` (`9.2.0`), alongside Docker `29.7.2` (`eclipse-mosquitto:2.0`). An `InProcessMessageBus` fallback mirrors Mosquitto auth/ACL/segmentation rules for deterministic multi-seed experiments, while live Docker/Mosquitto integration was verified independently against running containers. A 7-tab Streamlit dashboard provides telemetry replay, network/process inspection, incident management, audited comparison, and CSV/JSON export.

## 7. Results
### A. Configuration Comparison (Held-Out `seed=202`)
Table I summarizes the audited comparison across all 6 scenarios (`3,600` ticks, `6` attack events). Detector-specific metrics are marked `N/A` for `Baseline` and `Config_A` because those configurations have no anomaly detectors.

| Configuration | ASR | Events Detected | Event Det. Rate | Mean Event Latency (s) | Tick TP | Tick FP | Tick TN | Tick FN | Tick Precision | Tick Recall | Tick F1 | Tick FPR | CPU Time (s) | Peak RSS (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline** | 0.8333 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | 0.3108 | 198.14 |
| **Config_A** | 0.3333 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | 0.3524 | 200.04 |
| **Config_B** | 0.3333 | 6 / 6 | 1.0000 | 0.0 | 509 | 224 | 2600 | 267 | 0.6944 | 0.6559 | 0.6746 | 0.0793 | 2.1549 | 203.40 |

### B. Attack-Wise Performance (`Config_B`, `seed=202`)
| Scenario | Attack | Attempted | Accepted | Blocked | Successful | Detected | Latency (s) | Attribution |
|---|---|---:|---:|---:|---|---|---|---|
| `S1_unauth_cmd` | `A1` | 7 | 0 | 7 | False | True | 0.0 | `NETWORK` |
| `S1_unauth_cmd` | `A3` | 14 | 0 | 14 | False | True | 0.0 | `NETWORK` |
| `S2_setpoint_tamper` | `A2` (remote) | 1 | 0 | 1 | False | True | 0.0 | `NETWORK` |
| `S2b_compromised_cred_tamper` | `A2` (`hmi_local`) | 1 | 1 | 0 | True | True | 0.0 | `PROCESS` |
| `S3_sensor_spoof` | `A4` | 1 | 1 | 0 | True | True | 0.0 | `PROCESS` |
| `S4_flooding` | `A5` | 3050 | 65 | 2985 | False | True | 0.0 | `NETWORK` |

### C. False-Positive Breakdown (`Config_B`)
Of the `224` false-positive ticks (`7.93%` of `2,824` negative ticks), `22` occurred in `S0_normal` (`3.67%`), `29` in `S1_unauth_cmd`, `22` in `S2_setpoint_tamper`, `27` in `S4_flooding`, `61` in `S2b_compromised_cred_tamper`, and `63` in `S3_sensor_spoof`.

## 8. Discussion
The experimental results highlight a clear separation of responsibilities between preventive and detective controls. Configuration A's segmentation, ACLs, and gateway reduced ASR from `0.8333` to `0.3333` by neutralizing unauthenticated access (`A1`), remote equipment shutdown (`A3`), out-of-bounds remote setpoint tampering (`A2`), and 97.9% of flooding packets (`A5`: `2,985/3,050` blocked). However, Configuration A could not prevent `S2b` (valid `hmi_local` credentials) or `S3` (local sensor spoofing), both of which caused physical safe-range breaches in *Frozen Meat*. Configuration B's process-aware detector closed this visibility gap, detecting `S2b` and `S3` at `0.0 s` latency via `PROCESS` attribution, while `NETWORK` attribution captured `A1`, `A2_remote`, `A3`, and `A5`.

The difference between event-level recall (`1.0000`) and tick-level recall (`0.6559`) arises because sparse-command attacks (`A1`, `A2_remote`, `A3`) are blocked immediately upon packet arrival while their scheduled evaluation windows span 30–180 ticks. Similarly, elevated tick-level false positives in `S2b` (`61`) and `S3` (`63`) reflect post-attack thermal recovery transients after `end_tick` rather than steady-state false alarms.

## 9. Limitations and Threats to Validity
This study is a software-based simulation and does not represent validation on physical supermarket refrigeration hardware or live commercial networks. The lumped-parameter thermal model omits refrigerant pressure dynamics and multi-rack coupling. Multi-seed batch experiments used `InProcessMessageBus` for determinism while Docker/Mosquitto segmentation was verified separately. Finally, Configuration B is detective-only; automated safety interlocks to reduce `ASR` below `0.3333` remain future work.

## 10. Conclusion and Future Work
Integrating NIST-aligned network segmentation and gateway controls with causal network and process-aware anomaly detection provides measurable, complementary protection in a simulated supermarket refrigeration environment: preventive controls block `4/6` attack scenarios (`ASR` `0.8333 -> 0.3333`), while dual-layer detection achieves `6/6` event detection at `0.0 s` latency with modest computational overhead (`+1.80 s` CPU time across `3,600` ticks, `+3.36 MB` peak RSS). Future work will investigate automated safe-mode interlocks for `Config_B` and hardware-in-the-loop validation.

## References
[1] S. Khan and S. E. Madnick, "Protecting Chiller Systems from Cyberattack Using a Systems Thinking Approach," *Network*, vol. 2, no. 4, pp. 606–627, Nov. 2022, doi: 10.3390/network2040035.  
[2] K. Stouffer *et al.*, *Guide to Operational Technology (OT) Security*, NIST Special Publication 800-82 Rev. 3, National Institute of Standards and Technology, Sep. 2023, doi: 10.6028/NIST.SP.800-82r3.  
[3] F. Zare, P. Mahmoudi-Nasr, and R. Yousefpour, "A Real-Time Network Based Anomaly Detection in Industrial Control Systems," *International Journal of Critical Infrastructure Protection*, vol. 45, art. 100676, Apr. 2024, doi: 10.1016/j.ijcip.2024.100676.
