# Phase 8 — Final Approval Audit Report

**Audit Type:** Independent Read-Only Technical & Experimental Verification  
**Scope:** Phase 8 Final Implementation & `results/phase8_final/`

---

## 1. Executive Verdict

**Verdict: APPROVED** *(for the software-based simulation research prototype, subject to the documented scope and limitations below).*

All six audit tasks (**F-01** through **F-06**) were independently verified against raw CSV/JSON artifacts, source code, and SHA-256 checksums. No code, configuration, or historical dataset was modified during this audit.

---

## 2. Evidence Examined (Exact File Paths)

- `results/phase8/preservation_checksums_before.json`
- `results/phase8_remediation/response_logs.csv`
- `results/phase8_final/response_logs.csv`
- `results/phase8_final/ground_truth.csv`
- `results/phase8_final/risk_decisions.csv`
- `results/phase8_final/resilience_by_scenario.csv`
- `results/phase8_final/config_comparison_5seed.csv`
- `results/phase8_final/statistical_tests.csv`
- `results/phase8_final/runtime_summary.csv`
- `results/phase8_final/phase8_summary.json`
- `src/attacks/injector.py`, `src/security/risk_engine.py`, `src/experiments/evaluate_phase8.py`

---

## 3. Verification Results (F-01 through F-06)

### F-01: `A8` Containment (**Verified**)
- `results/phase8_final/response_logs.csv` confirms `A8` (`S7_compromised_maint_evasion`) triggered `SIMULATED_SAFE_MODE_CONTAINMENT` on **5/5** held-out seeds:
  - `seed=202`: `tick=280`, `risk_score=0.9145` (`rolling_edge_60s=31>=20; rolling_anom_30s=6`), `45` pre-containment breach ticks (`max_physical_temp_c = -14.1071 °C`)
  - `seed=303`: `tick=265`, `risk_score=0.9280` (`rolling_edge_60s=34>=20`), `56` breach ticks (`-13.8603 °C`)
  - `seed=404`: `tick=265`, `risk_score=0.9235` (`rolling_edge_60s=33>=20`), `59` breach ticks (`-14.0965 °C`)
  - `seed=505`: `tick=285`, `risk_score=0.9235` (`rolling_edge_60s=33>=20`), `31` breach ticks (`-14.1071 °C`)
  - `seed=606`: `tick=260`, `risk_score=0.9100` (`rolling_edge_60s=30>=20`), `65` breach ticks (`-14.0667 °C`)
- **ASR Definition:** `AttackOutcome.successful` in `injector.py` marks `successful=True` whenever `breach_ticks > 0` for thermal attacks; thus `C3` `ASR = 0.1818` reflects **pre-containment physical breaches** (`A6` + `A8`), not post-containment evasion.

### F-02: `F3` Defrost False Positive (**Verified**)
- **Original (`results/phase8_remediation/`):** `seed=505`, `chilled_dairy`, `tick=245`, `risk_score=0.7578` (`large_temp_error=3.56;IsolationForest_score=-0.001<0.000`).
- **Final (`results/phase8_final/`):** Active defrost (`ticks 200–250`, `seed=505`) was attenuated (`risk_score=0.6018..0.6082`, `High`, `0` containments). Once `defrost_on` turned `False` at `tick=251`, `chilled_dairy` remained at `5.78 °C` (`large_temp_error=3.78 -> 3.72` while cooling), triggering `1` post-defrost recovery containment at `seed=505`, `tick=253` (`risk_score=0.7662`).
- **Assessment:** `tick=253` is a genuine **false positive** during normal post-defrost cooling recovery. Any future post-defrost grace window must be conditioned on `compressor_on == True` and `dT_dt < 0` (verified cooling) so genuine post-defrost compressor-off attacks are not suppressed.

### F-03: ASR & Security Metrics (**Independently Recalculated**)
- Recalculated from `results/phase8_final/ground_truth.csv` (`55` attack outcomes per config = `11` attacks × `5` seeds):
  - `C0`: `45 / 55 = 0.8182`
  - `C1`: `25 / 55 = 0.4545`
  - `C2`: `25 / 55 = 0.4545`
  - `C3`: `10 / 55 = 0.1818` (`5` from `A6` pre-containment + `5` from `A8` pre-containment)
- Distinguishes **physical safety breach rate** (`0.1818` in `C3`) from **post-containment evasion rate** (`0.0000` for `A1`–`A10` once contained).

### F-04: Statistical Validity (**Independently Recalculated**)
- Recalculated from `results/phase8_final/resilience_by_scenario.csv` (`75` pairs = `15` scenarios × `5` seeds):
  - `C0 vs C1` (`safety_violation_duration_s`): `n=75`, `zero=60`, `n_eff=15`, `W=0.0`, `p=0.000655`, `d=0.4393`
  - `C2 vs C3` (`safety_violation_duration_s`): `n=75`, `zero=57`, `n_eff=18`, `W=1.0`, `p=0.000232`, `d=0.4871`
  - `C2 vs C3` (`max_temp_deviation_c`): `n=75`, `zero=57`, `n_eff=18`, `W=1.0`, `p=0.000232`, `d=0.4714`
- **Validity Note:** Only **5** independent seeds exist; the `75` paired observations span `15` deterministic scenario structures. These Wilcoxon tests represent **exploratory within-suite evidence**, not confirmatory population-level inference.

### F-05: Performance (**Independently Recalculated**)
- `C2`: `19.7344 s` total (`3.9469 s/seed`, `0.4385 ms/tick`, batch `sklearn` per scenario).
- `C3`: `341.9376 s` total (`68.3875 s/seed`, `7.5986 ms/tick`, `17.327x` `C2`).
- **Explanation:** `C2` runs vectorized batch `IsolationForest` scoring once per scenario (`600` rows/call), whereas `C3` executes online per-tick single-row `decision_function()` calls (`180,000` calls across 5 seeds) plus `shap.TreeExplainer` (`1.0561 s` total).

### F-06: Reproducibility & Preservation (**Verified**)
- `results/phase8_final/response_logs.csv`: `31` rows, all `10` required columns present (`scenario_id`, `seed`, `zone_id`, `tick`, `risk_decision_tick`, `risk_score`, `risk_level`, `action_taken`, `triggering_reason`, `details`).
- **44-file SHA-256 baseline:** `44 / 44` matched (`0` mismatches).
- `results/phase8/` and `results/phase8_remediation/` intact.

---

## 4. Remaining Limitations
- Pre-containment breaches in `A6` (`103–135` ticks) and `A8` (`31–65` ticks).
- `1` post-defrost recovery false containment (`F3`, `seed=505`, `tick=253`, `availability = 0.9997`).
- `5` independent seeds (`n_eff = 15..18`), exploratory statistical power only.
- Software-only Digital Twin without physical refrigeration hardware or live supermarket ICS validation.
