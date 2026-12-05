# PHASE 8 — Implementation Report

**Project:** An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems  
**Architecture Pattern:** **Detect → Explain → Prioritize → Adapt → Recover**

---

## 1. Implemented Modules & Configurations

1. **Digital Twin Extensions ([digital_twin.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/simulator/digital_twin.py)):**
   - Extends `ZoneSimulator` and `RefrigerationPlantSimulator` with diurnal ambient temperature variation (`diurnal_amp_c=2.5`, `diurnal_period_s=600.0`), gradual sensor drift (`set_sensor_drift`), and controlled equipment faults `F1`–`F4` (`F1` compressor degradation, `F2` sensor noise malfunction, `F3` abnormal defrost, `F4` sudden load change).
   - Preserves strict separation between `physical_temp_c` (ground truth) and `reported_temp_c` (telemetry).
2. **Extended Scenario Suite ([scenarios_v2.yaml](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/configs/scenarios_v2.yaml), [injector_v2.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/attacks/injector_v2.py)):**
   - Adds `A6` (gradual sensor drift), `A7` (intermittent setpoint pulses), `A8` (compromised maintenance account under rate limit), `A9` (combined flooding + HMI tamper), `A10` (low-rate evasion), and `F1`–`F4` normal faults alongside `A1`–`A5`.
3. **Detector Benchmarking ([benchmark.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/detection/benchmark.py)):**
   - Benchmarks `IsolationForest`, `OneClassSVM`, `LocalOutlierFactor(novelty=True)`, and `PhysicsOnly` under identical `StandardScaler` preprocessing, `train_seed=42`, and `val_seed=101` threshold calibration.
4. **Explainable AI ([xai.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/detection/xai.py)):**
   - Verifies model compatibility explicitly: uses `shap.TreeExplainer` for `IsolationForest` and model-agnostic `permutation_perturbation` for `OneClassSVM` and `LocalOutlierFactor`, combined with physics-rule evidence.
   - Runs on-demand for `High` / `Critical` alerts to preserve real-time efficiency.
5. **Risk-Adaptive Engine & Simulated Response ([risk_engine.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/risk_engine.py), [response.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/response.py), [resilience.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/resilience.py)):**
   - Computes $R = 0.30 L + 0.30 I + 0.20 E + 0.20 C$ across 4 tiers (`Low`, `Medium`, `High`, `Critical`).
   - Calibrates containment persistence $K \in \{2, 3\}$ on `val_seed=101` (`S0` + `F1`–`F4`), freezing `persistence_k = 3`.
   - `SimulatedResponseController` executes safe, simulated containment (setpoint restore, override clear, spoof/drift clear, compromised session revocation).
6. **5-Seed Evaluation & Dashboard ([evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py), [app.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/dashboard/app.py)):**
   - Evaluates `C0`–`C3` across 5 held-out seeds (`202, 303, 404, 505, 606`), exports all CSV/JSON/PNG outputs to `results/phase8/`, and adds Tab 8 (`Phase 8 (C3 XAI & Risk-Adaptive)`) to the Streamlit dashboard.
