# Final Figure and Table Register

## Figures (Verified Against Underlying Data)
1. **Fig. 1 (`C0`–`C3` Resilience):** [c0_to_c3_resilience.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/results/phase8_final/plots/c0_to_c3_resilience.png) (`results/phase8_final/config_comparison_5seed.csv`)
2. **Fig. 2 (Detector Benchmarking):** [detector_benchmark.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/results/phase8_final/plots/detector_benchmark.png) (`results/phase8_final/benchmark_models.csv`)
3. **Fig. 3 (Thermal Spoofing Trace):** [thermal_spoofing_example.png](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/paper/figures/thermal_spoofing_example.png) (`results/phase3/telemetry.csv`)

## Embedded Tables in `FINAL_IEEE_MANUSCRIPT.md`
- **Table I:** Risk-Engine Component Definitions ($L, I, E, C$) → `src/security/risk_engine.py`
- **Table II:** Attack Families (`A1`–`A10`, `11` outcomes/seed) & Faults (`F1`–`F4`) → `configs/scenarios_v2.yaml`, `results/phase8_final/ground_truth.csv`
- **Table III:** Audited Configuration Comparison (`C0`–`C3`, Aggregate & Thermal ASR) → `results/phase8_final/config_comparison_5seed.csv`, `confidence_intervals.csv`, `runtime_summary.csv`
- **Table IV:** Detector Benchmarking & Ablation (5 Seeds) → `results/phase8_final/benchmark_models.csv`, `benchmark_runtimes.csv`, `ablation_results.csv`
- **Table V:** Exploratory Paired Wilcoxon Signed-Rank Tests → `results/phase8_final/statistical_tests.csv`
