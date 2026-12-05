# Limitations and Unresolved Issues

1. **Software-Only Simulation:** All thermal dynamics, MQTT traffic, and attack behaviours are generated in a discrete-time software testbed rather than on physical supermarket refrigeration hardware or live commercial controllers.
2. **Simplified Thermal Physics:** The 1 Hz lumped-parameter model omits refrigerant pressure loops, evaporator icing accumulation, multi-compressor rack coupling, and thermal inertia of packaged food.
3. **In-Process Bus vs. Live Broker in Bulk Experiments:** Multi-seed batch experiments (`scenario_runner.py`, `evaluate_phase4.py`) use `InProcessMessageBus` for determinism and speed; Dockerized Mosquitto and network segmentation were verified separately via live integration tests.
4. **Detective-Only Anomaly Response (`Config_B`):** `Config_B` achieves 6/6 event detection at 0.0 s latency, including compromised `hmi_local` (`S2b`) and sensor spoofing (`S3`), but does not automatically trip a safety interlock, leaving `ASR = 0.3333` equal to `Config_A`.
5. **Post-Attack Recovery False Positives:** 124 of the 224 tick-level false positives in `Config_B` (`S2b: 61`, `S3: 63`) occur during post-attack cooling recovery rather than normal steady-state operation (`S0_normal: 22`, or 3.67%).
6. **Sparse-Packet Attack Recall at Tick Level:** For blocked sparse attacks (`A1`, `A2_remote`, `A3`), idle ticks inside the scheduled attack window are not anomalous, producing a tick-level recall of `0.6559` even though event-level detection is `1.0000` (6/6).
7. **Trusted-Host Assumption in Docker:** Host users with Docker daemon privileges can inspect or attach to internal Docker networks (`ot_field_net`, `dmz_net`); segmentation isolates `remote_it_net` containers from OT/DMZ networks.
8. **Windows Bind-Mount Permissions:** Mosquitto logs non-fatal world-readable permission warnings on Windows Docker Desktop mounts for `passwd` and `acl.conf`.
