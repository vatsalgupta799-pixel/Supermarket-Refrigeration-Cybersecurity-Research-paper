# 04 — Proposed Advanced Framework Architecture (6 Layers)

> **Safety Boundary:** All simulated responses in Layer 6 operate exclusively on the software-based `RefrigerationPlantSimulator` and `InProcessMessageBus`. The framework never connects to or controls physical industrial refrigeration equipment.

---

## System Architecture Diagram

```mermaid
flowchart TB
    subgraph L1["Layer 1: Refrigeration Digital Twin"]
        Z["3 Zones (Dairy, Frozen, Produce)<br/>[Verified Existing]"]
        D["Door Opens, Defrost, Noise<br/>[Verified Existing]"]
        F["Diurnal Ambient, Faults F1-F4, Drift<br/>[Proposed Enhancement]"]
        Z <--> D
        Z <--> F
    end

    subgraph L2["Layer 2: Network Security"]
        M["MQTT Auth & Role ACLs<br/>[Verified Existing]"]
        S["Docker Segmentation (OT/DMZ/IT)<br/>[Verified Existing]"]
        G["RestrictedRemoteGateway<br/>[Verified Existing]"]
        M --> S --> G
    end

    subgraph L3["Layer 3: Cyber-Physical Anomaly Detection"]
        ND["Network Detectors<br/>(IF, OCSVM, LOF)"]
        PD["Process Detectors<br/>(Physics Residual + IF/OCSVM/LOF)"]
        HF["Hybrid Fusion Engine"]
        ND --> HF
        PD --> HF
    end

    subgraph L4["Layer 4: Explainable AI (XAI)"]
        SHAP["SHAP Feature Attribution<br/>(TreeExplainer / Permutation)"]
        RULE["Physics-Rule Evidence<br/>(Residual, Std, State Mismatch)"]
        SHAP --> EXP["Structured Incident Explanation"]
        RULE --> EXP
    end

    subgraph L5["Layer 5: Risk-Adaptive Decision Engine"]
        RISK["Risk Scorer: R(L, I, E, C) in [0, 1]"]
        POL["Risk Tier Policy (Low / Med / High / Critical)"]
        RISK --> POL
    end

    subgraph L6["Layer 6: Simulated Response & Resilience"]
        RESP["Session Revoke / Safe-Mode Fallback / Operator Alert"]
        RESM["Resilience Tracker (Violation Time, Recovery, Availability)"]
        RESP --> L1
        L1 --> RESM
    end

    L1 --> L2
    L2 --> L3
    L1 -->|"Reported Telemetry Only"| L3
    L3 --> L4 --> L5 --> L6
```

---

## Layer Specifications

### Layer 1 — Refrigeration Digital Twin
- **[Verified Existing Implementation]:** 3 zones (`chilled_dairy`, `frozen_meat`, `fresh_produce`), discrete-time thermal balance, hysteresis thermostat, scheduled defrost, stochastic door-open disturbances, independent `physical_temp_c` vs. `reported_temp_c`.
- **[Proposed Enhancement]:**
  - Diurnal ambient temperature curve $T_{\text{amb}}(t) = 22.0 + 3.0 \sin(2\pi t / 86400)$ (or accelerated cycle).
  - Normal equipment faults (`F1` compressor degradation, `F2` sensor malfunction/bias, `F3` abnormal defrost, `F4` sudden load change) to test fault-vs-attack discrimination.

### Layer 2 — Network Security
- **[Verified Existing Implementation]:** Reuses `src/security/auth.py`, `src/security/gateway.py`, `src/comms/bus.py`, `docker/docker-compose.yml`, and `docker/mosquitto/acl.conf` unchanged.

### Layer 3 — Cyber-Physical Anomaly Detection
- **Recommended Models (Feasibility + Research Value):**
  - **Unsupervised Primary Benchmark:** `IsolationForest` (existing baseline), `OneClassSVM` (`rbf` kernel, `nu=0.01`), and `LocalOutlierFactor` (`novelty=True`) — all trained strictly on normal (`S0` + normal disturbances) data.
  - **Physics-Based Residual Detector:** Retained and extended with adaptive fault-aware residuals.
  - **Supervised Reference Upper Bound (Optional):** `RandomForestClassifier` evaluated *only* via leave-one-attack-out cross-validation so it never leaks into unsupervised claims.
  - *Excluded:* Heavy deep-learning sequence models (LSTM-AE) to keep CPU/RAM overhead within OT constraints and avoid overfitting small synthetic runs.

### Layer 4 — Explainable AI (XAI)
- **[Proposed Enhancement]:**
  - **Tree-based SHAP (`shap.TreeExplainer`):** Computes per-feature marginal contributions on `IsolationForest` / `RandomForest` alerts in milliseconds.
  - **Permutation Feature Importance:** Validates global feature rankings on validation folds.
  - **Physics-Rule Evidence:** Pairs SHAP attributions with human-readable physical evidence (e.g., `"frozen_meat: reported=-18.0°C constant (std=0.000) while compressor=OFF for 25s"`).

### Layer 5 — Risk-Adaptive Decision Engine
Transparent, normalized risk score $R \in [0, 1]$ for each correlated incident:
$$R = w_L \cdot L + w_I \cdot I + w_E \cdot E + w_C \cdot C, \quad w_L + w_I + w_E + w_C = 1.0$$
- **Likelihood ($L \in [0,1]$):** Normalized anomaly confidence + multi-layer corroboration (`BOTH` > `PROCESS` > `NETWORK`).
- **Operational Impact ($I \in [0,1]$):** Predicted/observed temperature deviation relative to zone safe band.
- **Exposure ($E \in [0,1]$):** `1.0` if remote/unauthenticated path, `0.7` if compromised internal HMI, `0.3` if local sensor only.
- **Equipment Criticality ($C \in [0,1]$):** `frozen_meat = 1.0` (high spoilage/safety risk), `chilled_dairy = 0.8`, `fresh_produce = 0.6`.
- **Default Weights:** $w_L=0.30, w_I=0.30, w_E=0.20, w_C=0.20$ (subject to $\pm 0.10$ sensitivity analysis).

| Risk Tier | Score $R$ | Simulated Adaptive Response |
|---|---|---|
| **Low** | $[0.00, 0.35)$ | Log event + dashboard notice |
| **Medium** | $[0.35, 0.60)$ | Prioritize operator alert + increase telemetry audit rate |
| **High** | $[0.60, 0.80)$ | Restrict remote gateway commands + lock setpoint changes |
| **Critical** | $[0.80, 1.00]$ | Revoke compromised `hmi_local` session + engage local safe-mode hysteresis controller + ignore spoofed sensor |

### Layer 6 — Simulated Response & Resilience
- **[Proposed Enhancement]:** Executes the Layer 5 containment action in the simulator and records cyber-physical resilience metrics (safety violation duration, max temperature deviation, recovery time, equipment availability).
