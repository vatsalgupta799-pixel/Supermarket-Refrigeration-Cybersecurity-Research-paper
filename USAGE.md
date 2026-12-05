# Usage & Reproduction Guide

> **Research Scope Notice:** This software prototype is an isolated, software-based simulation for academic research. It is **not** production-ready industrial control software and must not be deployed to live refrigeration infrastructure.

## 1. Environment Setup

```powershell
python -m pip install -r requirements.txt
```

## 2. Run Automated Tests

```powershell
python -m pytest -v
```

## 3. Reproduce Experimental Results

1. **Normal-Operation Simulator Sample (Phase 1):**
   ```powershell
   python -m src.simulator.run_sim --duration 600 --seed 42 --output results/sample_normal_telemetry.csv
   ```
2. **Controlled Attack Simulation Suite across Baseline, Config A, and Config B (Phase 3):**
   ```powershell
   python -m src.experiments.scenario_runner --output-dir results/phase3
   ```
3. **Anomaly Detection, Fusion & Held-Out Evaluation (Phase 4):**
   - Training: `S0_normal` (`seed=42`)
   - Threshold Calibration: `S0_normal` (`seed=101`)
   - Held-Out Evaluation: all 6 scenarios (`seed=202`)
   ```powershell
   python -m src.experiments.evaluate_phase4 --output-dir results/phase4
   ```

## 4. Launch the Security Monitoring Dashboard (Phase 5)

```powershell
python -m streamlit run src/dashboard/app.py
```

Open the local URL printed by Streamlit (default `http://localhost:8501`). Use the sidebar to switch between `Baseline`, `Config_A`, and `Config_B`, scenarios (`S0_normal`–`S4_flooding`), and seeds (`42`, `101`, `202`).
