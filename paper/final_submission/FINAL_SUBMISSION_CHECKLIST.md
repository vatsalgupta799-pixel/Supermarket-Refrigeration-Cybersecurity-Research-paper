# Final Submission Checklist

- [x] **Attack count & denominator consistency:** `10` families (`A1`–`A10`, `A2` + `A2_HMI`) = `11` outcomes/seed × `5` seeds = `55` total outcomes (`50` thermal, `5` flooding).
- [x] **ASR terminology correctness:** Aggregate ASR (`0.8182 -> 0.4545 -> 0.1818`), Thermal Physical-Breach ASR (`0.8000 -> 0.5000 -> 0.2000`), and Post-Containment Evasion (`0.0000`) explicitly separated.
- [x] **A8 permission-path consistency:** `remote_maint` → `RestrictedRemoteGateway` → DMZ `gateway` identity accurately documented.
- [x] **Tick-level vs. event-level detection:** `C3` `event_detection_rate = 1.0000` vs. `tick_f1 = 0.3310` explained via early-containment window truncation.
- [x] **XAI evaluation scope:** `shap.TreeExplainer` (`1.0561 s`) in 5-seed study vs. `permutation_perturbation` unit-test-only explicitly stated.
- [x] **Risk equation definitions:** $L, I, E, C$, thresholds, `rolling_edge_60s`, `rolling_anom_30s`, `critical_window`, and `defrost_benign_context` documented (Table I).
- [x] **Metric & CI definitions:** All 12 metrics and `1,000`-resample bootstrap CIs over `n=5` seeds defined.
- [x] **Statistical limitations:** `5` independent seeds and exploratory Wilcoxon tests (`n_eff=15..18`) disclosed.
- [x] **Figure & table completeness:** Tables I–V embedded and referenced; Figs. 1–3 mapped to verified PNGs.
- [x] **Citation verification:** All 7 references (`[1]`–`[7]`) verified with full authors and DOIs.
- [x] **Simulation-only limitations:** Software Digital Twin scope and absence of hardware/live ICS validation disclosed.
- [x] **Preservation of original artifacts:** 44 Phase 1–7 files, `results/phase8/`, `results/phase8_remediation/`, `results/phase8_final/`, `src/`, `configs/` untouched; no commit/push.
- [ ] **PDF export:** Not generated (`pandoc`/`xelatex`/`wkhtmltopdf` unavailable on host).
