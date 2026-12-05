# Final Figure and Table Register

All paths below are relative to the repository root. Figures are stored in the repository; the manuscript source should embed or reference these paths when exported.

## Figures

1. **Figure 1 — C0–C3 resilience comparison:** `results/phase8_final/plots/c0_to_c3_resilience.png`
   - Source data: `results/phase8_final/config_comparison_5seed.csv`
2. **Figure 2 — Detector benchmarking:** `results/phase8_final/plots/detector_benchmark.png`
   - Source data: `results/phase8_final/benchmark_models.csv`
3. **Figure 3 — Thermal spoofing trace:** `paper/figures/thermal_spoofing_example.png`
   - Source data: `results/phase3/telemetry.csv`

## Tables embedded in the final manuscript

- **Table I — Risk-engine component definitions (L, I, E, C):** `src/security/risk_engine.py`
- **Table II — Attack families (A1–A10, 11 evaluated outcomes per seed) and faults (F1–F4):** `configs/scenarios_v2.yaml`, `results/phase8_final/ground_truth.csv`
- **Table III — Audited configuration comparison (C0–C3, aggregate and thermal ASR):** `results/phase8_final/config_comparison_5seed.csv`, `confidence_intervals.csv`, `runtime_summary.csv`
- **Table IV — Detector benchmarking and ablation:** `results/phase8_final/benchmark_models.csv`, `benchmark_runtimes.csv`, `ablation_results.csv`
- **Table V — Exploratory paired Wilcoxon signed-rank tests:** `results/phase8_final/statistical_tests.csv`

## Export checks

Before submission, verify that the exported PDF contains all five tables and all three figures at readable resolution, with captions and cross-references intact. Do not use local absolute paths such as `file:///C:/...` in published documentation.
