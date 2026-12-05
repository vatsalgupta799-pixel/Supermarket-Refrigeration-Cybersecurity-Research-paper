# Figures and Tables Directory

## Part I — Architectural & Workflow Diagrams (Mermaid)

### Fig. 1: System Architecture Diagram
```mermaid
flowchart TB
    subgraph REMOTE["Remote / IT Zone (remote_it_net)"]
        REM["Remote Maintenance Client / Attack Injector"]
    end
    subgraph DMZ["DMZ / Security Gateway (dmz_net)"]
        GW["RestrictedRemoteGateway<br/>(Allowlist, Bounds, Rate Limit)"]
        MOSQ["Mosquitto MQTT Broker / InProcessMessageBus<br/>(Auth + Per-Role Topic ACLs)"]
    end
    subgraph OT["OT Refrigeration Zone (ot_field_net - internal)"]
        SIM["RefrigerationPlantSimulator<br/>(Chilled Dairy, Frozen Meat, Fresh Produce)"]
        CTRL["Thermostat & Equipment Controller"]
        SIM <--> CTRL
    end
    subgraph DETECT["Configuration B Detection & Fusion"]
        NAD["NetworkAnomalyDetector (IsolationForest)"]
        PAD["ProcessAwareDetector (Physics + IsolationForest)"]
        FUSE["correlate_alerts() Incident Engine"]
        NAD --> FUSE
        PAD --> FUSE
    end
    REMOTE -->|"Baseline: Direct | Config A/B: Gateway"| GW
    GW <--> MOSQ
    CTRL <--> MOSQ
    MOSQ --> NAD
    SIM -->|"Reported Telemetry Only"| PAD
```

### Fig. 2: Threat Model Diagram (A1–A5)
```mermaid
flowchart LR
    ATK["Adversarial Actions"] --> A1["A1: Unauthorised MQTT Access<br/>(Anonymous / Rogue Client)"]
    ATK --> A2R["A2 (Remote): Out-of-Bounds Setpoint<br/>via Remote Path"]
    ATK --> A2C["A2 (Compromised HMI): Authorised<br/>hmi_local Setpoint Tampering"]
    ATK --> A3["A3: Compressor Shutdown &<br/>Repeated Defrost Injection"]
    ATK --> A4["A4: Sensor Spoofing<br/>(Frozen Reported Temp vs Physical Drift)"]
    ATK --> A5["A5: MQTT Command Flooding<br/>(50 msg/s Burst)"]
```

### Fig. 3: Experimental Workflow
```mermaid
flowchart TD
    S0T["S0_normal (seed=42)"] --> TRAIN["Train Network & Process IsolationForest"]
    S0V["S0_normal (seed=101)"] --> CAL["Calibrate Decision Thresholds"]
    TRAIN --> CAL
    CAL --> EVAL["Held-Out Evaluation (seed=202, Scenarios S0-S4)"]
    EVAL --> B["Baseline (No Controls)"]
    EVAL --> A["Config A (Segmentation + Auth/ACL + Gateway)"]
    EVAL --> CB["Config B (Config A + Network & Process Detection)"]
    B & A & CB --> MET["Compute ASR, Event/Tick Metrics, Latency, CPU/RAM"]
```

### Fig. 4: Docker Network Segmentation Architecture
```mermaid
flowchart LR
    R["remote-client-placeholder<br/>(remote_it_net, internal: true)"] -. "Blocked at L3/DNS" .-> M["mosquitto-secure:1883"]
    D["DMZ Services / hmi_local<br/>(dmz_net)"] --> M
    O["OT Sensors & Controller<br/>(ot_field_net, internal: true)"] <--> M
```

### Fig. 5: Detection and Fusion Architecture
```mermaid
flowchart TD
    NET["Network Events (ts <= t)"] --> NF["5s Causal Window Features"] --> NIF["Network IsolationForest + Auth/ACL Rules"]
    TEL["Reported Telemetry (ts <= t)"] --> PF["Setpoint Error, dT/dt, Physics Residual, 10s Std"] --> PIF["Per-Zone Process IsolationForest + State Rules"]
    NIF --> F["Fusion Engine (NETWORK | PROCESS | BOTH)"]
    PIF --> F
    F --> INC["Incident Correlation (merge_gap <= 5 ticks)"]
```

---

## Part II — Quantitative Figures (`paper/figures/`)
1. [precision_recall_f1.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/precision_recall_f1.png) — Security and tick-level detection performance across `Baseline`, `Config_A`, and `Config_B` (`seed=202`).
2. [fpr_latency_comparison.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/fpr_latency_comparison.png) — False-positive rate and mean detection latency comparison.
3. [attack_wise_detection.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/attack_wise_detection.png) — Attack-wise detection status and latency in `Config_B`.
4. [overhead_comparison.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/overhead_comparison.png) — Total CPU time (s) and peak RSS memory (MB) overhead.
5. [confusion_matrices.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/confusion_matrices.png) — Tick-level confusion matrices (`3,600` ticks per configuration).
6. [thermal_spoofing_example.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/thermal_spoofing_example.png) — `S3_sensor_spoof` (`A4`) physical ground truth vs. spoofed reported telemetry (`seed=202`).

---

## Part III — Experimental Tables
- **Table I:** Audited Configuration Comparison (`results/phase5/audited_config_comparison.csv`)
- **Table II:** Attack-Wise Prevention & Detection Results (`results/phase4/phase4_attack_wise_results.csv`)
- **Table III:** Config_B False-Positive Tick Breakdown (`results/phase5/audited_summary.json`)
