# Reproducibility Guide

## 1. Verified Environment & Dependency Versions
- **OS:** Windows 11 (`Windows-11-10.0.26300-SP0`)
- **Python:** `3.13.7`
- **Docker:** `29.7.2` (Docker Compose `v5.5.0`, `eclipse-mosquitto:2.0`, `python:3.13-slim`)
- **Python Packages:**
  - `numpy==2.3.3`
  - `pandas==2.3.2`
  - `scikit-learn==1.7.2`
  - `pyyaml==6.0.4`
  - `paho-mqtt==2.2.0`
  - `psutil==7.2.2`
  - `matplotlib==3.10.7`
  - `streamlit==1.68.0`
  - `pytest==9.2.0`

## 2. Deterministic Seeds & Data Split Protocol
Defined in `configs/scenarios.yaml`:
- **Simulation step:** `dt_seconds = 1.0`, `duration_seconds = 600` per scenario, `ambient_temp_c = 22.0`.
- **Training set (normal only):** `S0_normal`, `seed = 42`.
- **Validation set for threshold calibration (normal only):** `S0_normal`, `seed = 101`.
- **Held-out evaluation set (all 6 scenarios):** `S0_normal`, `S1_unauth_cmd`, `S2_setpoint_tamper`, `S2b_compromised_cred_tamper`, `S3_sensor_spoof`, `S4_flooding` at `seed = 202`.

## 3. Exact Reproduction Commands
```powershell
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Run all 23 unit, integration, zero-leakage, and dashboard tests
python -m pytest -v

# 3. Generate Phase 1 normal telemetry sample
python -m src.simulator.run_sim --duration 600 --seed 42 --output results/sample_normal_telemetry.csv

# 4. Run Phase 3 controlled attack simulation suite (Baseline, Config_A, Config_B; seeds 42, 101, 202)
python -m src.experiments.scenario_runner --output-dir results/phase3

# 5. Run Phase 4 detection, fusion, and held-out evaluation (seed 202)
python -m src.experiments.evaluate_phase4 --output-dir results/phase4

# 6. Launch Phase 5 Streamlit dashboard
python -m streamlit run src/dashboard/app.py
```

## 4. Result File Descriptions
- `results/phase3/telemetry.csv`: 97,200 rows (3 configs × 6 scenarios × 3 seeds × 600 ticks × 3 zones) with `reported_temp_c`, `physical_temp_c`, `setpoint_c`, `compressor_on`, `defrost_on`, `door_open`, `power_kw`, `in_safe_range`, `is_spoofed`.
- `results/phase3/network_events.csv`: 125,166 broker/bus events (`connect`, `subscribe`, `publish`, `auth_failure`, `acl_denial`, `network_blocked`).
- `results/phase3/ground_truth.csv`: 54 attack-window summaries (`attempted`, `accepted`, `blocked`, `successful`, `safe_range_breached`, `breach_ticks`).
- `results/phase4/phase4_config_comparison.csv` & `phase4_summary.json`: Raw Phase 4 tick-level confusion matrices, event detection counts, latency, and `psutil` CPU/memory overhead.
- `results/phase4/phase4_attack_wise_results.csv`: Per-attack outcomes for `Baseline`, `Config_A`, and `Config_B` on `seed=202`.
- `results/phase5/audited_config_comparison.csv` & `audited_summary.json`: Audited comparison separating tick-level vs. event-level metrics and marking non-detector configs `N/A`.

## 5. Metric Definitions
- **Attack Success Rate (ASR):** $\text{Successful Attacks} / \text{Total Attacks}$.
- **Event Detection Rate:** $\text{Detected Attack Windows} / \text{Total Attack Windows}$ (detector-enabled configs only).
- **Event Detection Latency:** $t_{\text{first\_alert}} - t_{\text{attack\_start}}$ (seconds).
- **Tick-Level Precision / Recall / F1 / FPR / FNR:** Computed over all 3,600 ticks (`TP + FP + TN + FN = 3,600`) across the 6 held-out `seed=202` scenarios.
