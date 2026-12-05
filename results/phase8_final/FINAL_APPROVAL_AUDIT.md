# Phase 8 — Final Approval Audit Report

**Audit Type:** Independent Read-Only Technical & Experimental Verification  
**Scope:** Phase 8 Final Implementation & `results/phase8_final/`

---

## 1. Executive Verdict

**Verdict: APPROVED** *(for the software-based simulation research prototype, subject to the documented scope and limitations below).*

The six audit tasks (F-01 through F-06) were reported as independently verified against raw CSV/JSON artifacts, source code, and SHA-256 checksums. This report records the findings supplied by that audit; it is not a claim that the current repository was rerun in this publication-preparation pass.

---

## 2. Evidence Examined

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

### F-01: A8 Containment (Verified)
- `results/phase8_final/response_logs.csv` records `A8` (`S7_compromised_maint_evasion`) triggering `SIMULATED_SAFE_MODE_CONTAINMENT` on **5/5** held-out seeds:
  - seed 202: tick 280, risk 0.9145, 45 pre-containment breach ticks, max physical temperature -14.1071 °C.
  - seed 303: tick 265, risk 0.9280, 56 pre-containment breach ticks, max -13.8603 °C.
  - seed 404: tick 265, risk 0.9235, 59 pre-containment breach ticks, max -14.0965 °C.
  - seed 505: tick 285, risk 0.9235, 31 pre-containment breach ticks, max -14.1071 °C.
  - seed 606: tick 260, risk 0.9100, 65 pre-containment breach ticks, max -14.0667 °C.
- **ASR interpretation:** For thermal attacks, `AttackOutcome.successful` is true when `breach_ticks > 0`. Therefore C3 ASR 0.1818 represents pre-containment physical breaches in A6 and A8. It is not a post-containment evasion measurement.

### F-02: F3 Defrost False Positive (Verified)
- In the remediation outputs, seed 505, chilled dairy, tick 245 had a risk score of 0.7578 during active defrost.
- In the final outputs, active defrost ticks 200–250 were attenuated (risk 0.6018–0.6082, High, no containment). After defrost ended at tick 251, normal cooling recovery produced one containment at seed 505, tick 253 (risk 0.7662).
- This is a remaining false positive during normal post-defrost cooling recovery. Any future grace period should be conditioned on compressor operation and a verified negative temperature derivative so that real compressor-off attacks are not masked.

### F-03: ASR and Security Metrics (Recalculated in the Original Audit)
Recalculated from `results/phase8_final/ground_truth.csv` (55 outcomes/configuration):
- C0: 45/55 = 0.8182
- C1: 25/55 = 0.4545
- C2: 25/55 = 0.4545
- C3: 10/55 = 0.1818 (five A6 pre-containment breaches + five A8 pre-containment breaches)

**Metric limitation:** The evaluation does **not** calculate a separate post-containment evasion-rate metric. No numeric post-containment evasion rate (including 0.0000) is asserted here. C0–C2 do not have the C3 automated containment mechanism, so a post-containment comparison for those configurations is not applicable.

### F-04: Statistical Validity (Recalculated in the Original Audit)
From `results/phase8_final/resilience_by_scenario.csv` (75 scenario-seed pairs = 15 scenarios × 5 seeds):
- C0 vs C1 safety violation duration: n=75, zero differences=60, effective nonzero pairs=15, W=0.0, p=0.000655, Cohen's d=0.4393.
- C2 vs C3 safety violation duration: n=75, zero differences=57, effective nonzero pairs=18, W=1.0, p=0.000232, Cohen's d=0.4871.
- C2 vs C3 maximum temperature deviation: n=75, zero differences=57, effective nonzero pairs=18, W=1.0, p=0.000232, Cohen's d=0.4714.

**Validity note:** Only five independent random seeds were used. The paired tests are exploratory within-suite evidence, not confirmatory population-level inference.

### F-05: Performance (Recalculated in the Original Audit)
- C2: 19.7344 s total, 3.9469 s/seed, 0.4385 ms/tick.
- C3: 341.9376 s total, 68.3875 s/seed, 7.5986 ms/tick, approximately 17.327× C2.
- C2 uses vectorized batch Isolation Forest scoring; C3 uses online per-tick scoring and SHAP TreeExplainer.

### F-06: Reproducibility and Preservation (Verified in the Original Audit)
- Final response log: 31 rows with the ten required fields.
- 44-file SHA-256 baseline: 44/44 matched, zero mismatches.
- Original `results/phase8/` and `results/phase8_remediation/` outputs were reported intact.

---

## 4. Remaining Limitations

- A6 and A8 have physical safety breaches before containment.
- One F3 post-defrost recovery false containment remains (seed 505, tick 253; reported availability 0.9997).
- Only five independent held-out seeds were used; statistical results are exploratory.
- C3 has approximately 17.3× the per-tick CPU cost of C2.
- This is a software-only Digital Twin study; no physical refrigeration hardware or live supermarket ICS validation is claimed.

