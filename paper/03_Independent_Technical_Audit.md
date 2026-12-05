# Independent Technical Audit Report

**Scope:** Complete repository audit across simulation, MQTT communications, authentication/ACLs, Docker segmentation, gateway controls, A1–A5 attack injection, ground-truth logging, network/process detectors, fusion engine, evaluation pipeline, Streamlit dashboard, and test suite.

---

## 1. Verified System Invariants
1. **Independent Physical Ground Truth:** Verified in `src/simulator/refrigeration.py` and `tests/test_simulator.py` + `tests/test_attacks_and_scenarios.py`. `set_sensor_spoof()` alters `reported_temp_c` only; `physical_temp_c` evolves strictly via the discrete-time thermal energy balance.
2. **Zero Data / Label Leakage:** Verified in `src/detection/process_detector.py`, `src/detection/network_detector.py`, and `tests/test_detectors.py`:
   - `ProcessAwareDetector` output is invariant when `physical_temp_c` is replaced by `NaN`.
   - Mutating telemetry or network events at `tick > 100` leaves detector decisions at `tick <= 100` unchanged.
   - Train (`seed=42`, `S0_normal`), threshold calibration (`seed=101`, `S0_normal`), and held-out evaluation (`seed=202`, `S0`–`S4`) use disjoint seeds.
3. **Metric Reproducibility Cross-Check:**
   - Verified `tp + fp + tn + fn == 3600` (6 scenarios × 600 ticks) across `Baseline`, `Config_A`, and `Config_B` in `results/phase4/phase4_config_comparison.csv`.
   - Verified `Config_B` FP ticks (`224`) equal the exact sum of per-scenario non-attack alerted ticks (`S0_normal: 22`, `S1_unauth_cmd: 29`, `S2_setpoint_tamper: 22`, `S4_flooding: 27`, `S2b_compromised_cred_tamper: 61`, `S3_sensor_spoof: 63`).
   - Verified Phase 5 audited table (`results/phase5/audited_config_comparison.csv`) separates tick-level and event-level metrics and marks detector metrics `N/A` for `Baseline` and `Config_A`.
4. **Live Docker & Mosquitto Hardening:**
   - `docker/docker-compose.yml` removes host port `1884:1883` from `mosquitto-secure`; verified at runtime that `127.0.0.1:1884` times out, `remote-client-placeholder` (`remote_it_net`, `internal: true`) cannot resolve or reach `mosquitto-secure:1883`, and `dmz_net` clients (`hmi_local`) can publish with valid credentials.
5. **Automated Test Suite:** `python -m pytest -v` passes `23/23` tests across all 5 test modules, and live headless Streamlit startup returns HTTP `200`.

---

## 2. Identified Technical Weaknesses & Honest Findings
1. **A4 Sensor Spoofing Injection Path:** In `src/attacks/injector.py`, `A4` invokes `plant.set_sensor_spoof()` and `plant.apply_command("frozen_meat", "SET_COMPRESSOR", False)` directly on the simulator object to model a compromised local field sensor/actuator inside `ot_field_net`, rather than traversing the MQTT broker. This is realistic for a local OT compromise, but means `A4` does not generate MQTT `/command` traffic on the network bus.
2. **In-Process vs. Containerized Experiment Runner:** The full 6-scenario × 3-seed evaluation (`scenario_runner.py` and `evaluate_phase4.py`) executes over `InProcessMessageBus` for deterministic 1 Hz tick-by-tick reproducibility and speed, while Dockerized Mosquitto + network segmentation were verified independently in live integration tests.
3. **Host-Based `psutil` Overhead Boundary:** CPU time (`2.1549s` vs. `0.3524s`) and peak RSS (`203.40 MB` vs. `200.04 MB`) measure the Python process running simulation + scikit-learn detection on Windows 11, not isolated resource-constrained PLC/edge hardware.
4. **Post-Attack Recovery False Positives:** `124` of `224` FP ticks in `Config_B` occur in `S2b` (`61`) and `S3` (`63`) immediately after the attack window ends, while `frozen_meat` is still cooling back to `-18.0 °C`. Because the detector is causal and stateless across attack labels, it continues flagging the abnormal thermal state until normal setpoint equilibrium is restored.
5. **Detective-Only `Config_B`:** `Config_B` detects `S2b` and `S3` at `0.0s` latency (`event_detection_rate = 1.0`), but does not trigger automated physical interlocks, so its `ASR` (`0.3333`) equals `Config_A`.
6. **Non-Fatal `mosquitto-secure` File Permission Warnings:** Under Windows Docker Desktop bind mounts, Mosquitto logs `world readable permissions` warnings for `passwd` and `acl.conf`. Functional authentication and ACLs still enforce correctly, but Linux deployments should `chmod 0700` both files.
