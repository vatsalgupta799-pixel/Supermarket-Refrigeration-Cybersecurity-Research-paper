# Final Technical Consistency Report

| Correction Item | Evidence Source | Status |
|---|---|---|
| Completed Table I exact Operational Impact ($I$) formula and documented 6-step sequential calculation order of $L, I, E, C$ (including `attribution == "NONE"` early return) | `src/security/risk_engine.py` (lines 120–202) | **Verified in the prior technical audit** |
| Clarified A6 safe-mode response at tick 403, after attack window [150, 400] ends | `configs/scenarios_v2.yaml`, `results/phase8_final/response_logs.csv`, `results/phase8_final/risk_decisions.csv` | **Verified in the prior technical audit** |
| Reconciled 50 thermal attack outcomes + 5 flooding outcomes = 55 total evaluated attack outcomes | `configs/scenarios_v2.yaml`, `results/phase8_final/ground_truth.csv` | **Verified in the prior technical audit** |
| Clarified event-level detection vs. tick-level detection and C3 tick F1 0.3310 vs. event detection 1.0000 | `src/experiments/evaluate_phase8.py`, `results/phase8_final/config_comparison_5seed.csv` | **Verified in the prior technical audit** |
| Explained 0.9997 equipment availability across 25 non-attack scenario-seed combinations | `src/experiments/resilience.py`, `src/experiments/evaluate_phase8.py`, final CSV outputs | **Verified in the prior technical audit** |
| Replaced "zero-leakage" with "train/validation/held-out separation" | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md` | **Verified in the prior technical audit** |
| Updated conclusion's event-detection statement | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md`, final CSV outputs | **Verified in the prior technical audit** |
| Verified Figures 1–3 and Tables I–V are present and cross-referenced | Manuscript source and figure assets | **Verified in the prior technical audit** |
| Corrected ASR terminology; removed unsupported numeric post-containment evasion claim. The separate metric is not calculated by the evaluation code. | `src/attacks/injector.py`, `src/experiments/evaluate_phase8.py`, `results/phase8_final/ground_truth.csv` | **Corrected in this publication-preparation revision** |
| Clarified XAI evaluation scope (SHAP TreeExplainer in five-seed study; permutation perturbation unit-tested only) | `src/detection/xai.py`, `tests/test_phase8_framework.py` | **Verified in the prior technical audit** |
| Seven primary references and DOI identifiers documented | `paper/final_submission/FINAL_REFERENCE_LIST.md` | **Reference list link corrected in this publication-preparation revision** |
| Current GitHub CI test status | `.github/workflows/ci.yml` | **Pending workflow run** |
| PDF re-export and page-by-page visual inspection against current Markdown source | `paper/final_submission/FINAL_IEEE_MANUSCRIPT.md` | **Pending** |

**Scope of this report:** The statuses marked "prior technical audit" summarize the earlier audit evidence. They do not claim that tests or the full experiment were rerun during this publication-preparation revision.
