# 01 — Existing Project Audit

**Audit Type:** Read-only code, configuration, dataset, and documentation verification across Phases 1–6.  
**Preservation Status:** `README.md`, `Literature-Review/`, `results/phase3/`, `results/phase4/`, `results/phase5/`, and `paper/` were inspected without modification.

---

## 1. Verified Implemented Capabilities (Source-Code Grounded)

- **[Verified Existing Implementation] Refrigeration Process Simulator (`src/simulator/refrigeration.py`, `configs/scenarios.yaml`):**
  - Implements 3 zones (`chilled_dairy`, `frozen_meat`, `fresh_produce`) at $\Delta t = 1.0\text{ s}$, `ambient_temp_c = 22.0`.
  - Maintains independent `physical_temp_c` (trusted physical state) and `reported_temp_c` (sensor telemetry with Gaussian noise and optional spoofing).
  - Models hysteresis thermostat control, scheduled defrost cycles, and seeded stochastic door-open events (`np.random.default_rng`).
- **[Verified Existing Implementation] MQTT Communication, Auth, ACLs & Segmentation (`src/comms/`, `src/security/`, `docker/`):**
  - `InProcessMessageBus` provides a deterministic Python fallback mirroring auth, per-role topic ACLs, and `remote_it_net` segmentation.
  - `PahoMqttBus` connects to Eclipse Mosquitto 2.0 (`docker/docker-compose.yml`).
  - `mosquitto-secure` exposes no host ports and binds only to `ot_field_net` (`internal: true`) and `dmz_net`; `remote_it_net` (`internal: true`) is isolated at L3/DNS.
  - `RestrictedRemoteGateway` enforces source allowlisting (`remote_maint`), command allowlisting (`SET_SETPOINT` only), per-zone safe setpoint bounds, and sliding-window rate limiting (`5 req / 5 s`).
- **[Verified Existing Implementation] Controlled Attack Simulation (`src/attacks/injector.py`, `src/experiments/scenario_runner.py`):**
  - Implements A1–A5 across 6 scenarios (`S0_normal`, `S1_unauth_cmd`, `S2_setpoint_tamper`, `S2b_compromised_cred_tamper`, `S3_sensor_spoof`, `S4_flooding`) and 3 seeds (`42, 101, 202`).
  - Logs `attempted`, `accepted`, `blocked`, `successful`, `safe_range_breached`, and `breach_ticks` to `results/phase3/ground_truth.csv`.
- **[Verified Existing Implementation] Anomaly Detection, Fusion & Evaluation (`src/detection/`, `src/experiments/evaluate_phase4.py`, `reporting.py`):**
  - `NetworkAnomalyDetector`: 5s causal window `IsolationForest` + auth/ACL denial triggers.
  - `ProcessAwareDetector`: per-zone `IsolationForest` + physics residual, 10s rolling std, setpoint error, and compressor-state consistency (invariant to `physical_temp_c` and future ticks).
  - `correlate_alerts()`: attributes ticks (`NETWORK`, `PROCESS`, `BOTH`) and merges adjacent ticks (`gap <= 5`) into incidents.
  - Zero-leakage split: Train `S0_normal` (`seed=42`), Calibrate `S0_normal` (`seed=101`), Held-out Evaluate (`seed=202`).
- **[Verified Existing Implementation] Dashboard & Tests (`src/dashboard/app.py`, `tests/`):**
  - 7-tab Streamlit dashboard with safe CSV/JSON loaders and audited metric display (`N/A` for non-detector configs).
  - `23/23` Pytest tests pass.

---

## 2. Existing Experimental Findings (`seed=202`, 3,600 ticks/config)

- **[Existing Experimental Finding]** `Baseline`: `ASR = 0.8333` (5/6 attacks succeed), `CPU = 0.3108 s`, `Peak RSS = 198.14 MB`.
- **[Existing Experimental Finding]** `Config_A`: `ASR = 0.3333` (2/6 succeed: `S2b` compromised `hmi_local` and `S3` sensor spoofing), `CPU = 0.3524 s`, `Peak RSS = 200.04 MB`.
- **[Existing Experimental Finding]** `Config_B`: `ASR = 0.3333`, `Event Detection Rate = 6/6 (1.0000)`, `Mean Event Latency = 0.0 s`, `Tick Precision = 0.6944`, `Recall = 0.6559`, `F1 = 0.6746`, `FPR = 0.0793` (`224/2,824` negative ticks, of which `124` occur in post-attack thermal recovery in `S2b` and `S3`), `CPU = 2.1549 s`, `Peak RSS = 203.40 MB`.

---

## 3. Identified Weaknesses & Methodological Limitations

1. **Detective-Only `Config_B`:** Detection does not trigger automated containment or safe-mode response, so `ASR` remains `0.3333` (equal to `Config_A`).
2. **Single Anomaly Algorithm (`IsolationForest`):** No comparative benchmarking against One-Class SVM, Local Outlier Factor, or supervised baselines.
3. **Lack of Explainability:** Alerts emit only threshold/rule strings (e.g., `iforest_score=-0.12<-0.01`), without feature-level attribution (SHAP or permutation importance).
4. **No Fault vs. Attack Discrimination:** Normal equipment faults (compressor degradation, sensor drift, abnormal defrost) are not modelled, leaving fault-induced false positives untested.
5. **Single Held-Out Seed (`seed=202`):** No multi-seed confidence intervals or statistical significance tests on held-out evaluation.
6. **Constant Ambient Temperature (`22.0 °C`) & Simplified Attacks:** No diurnal ambient variation, gradual sensor drift (`A6`), intermittent setpoint tampering (`A7`), or low-rate evasion (`A10`).
7. **Literature Discrepancy Noted:** `Literature-Review/04-Literature-Search-Strategy.md` lists `Khan, M. T.` instead of `Khan, S.` (`10.3390/network2040035`) and `Zare, et al.` (`10.1016/j.ijcip.2024.100676`).
