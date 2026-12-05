# Final Submission Checklist

## Technical and scientific consistency

- [x] **Attack count and denominator:** 10 attack families (A1–A10, with A2 and A2_HMI as separate evaluated outcomes) produce 11 outcomes per seed × 5 held-out seeds = 55 total outcomes (50 thermal, 5 flooding).
- [x] **ASR terminology:** Aggregate ASR (0.8182 → 0.4545 → 0.1818) is distinguished from thermal physical-breach ASR. The 0.1818 C3 result represents pre-containment physical breaches in A6 and A8. A separate post-containment evasion-rate metric is not calculated by the evaluation code.
- [x] **A8 permission path:** remote_maint → RestrictedRemoteGateway → DMZ gateway identity is described consistently; the direct remote_maint broker ACL remains read-only.
- [x] **Event versus tick detection:** C2 event detection is 1.0000 across 55 evaluated attack windows, while tick-level F1 is 0.6378. C3 event detection and tick-level F1 (0.3310) are reported as distinct metrics.
- [x] **XAI scope:** SHAP TreeExplainer is used in the five-seed held-out evaluation for the Isolation Forest path. Permutation perturbation is unit-tested but not used in that held-out evaluation.
- [x] **Risk engine:** L, I, E, and C components, thresholds, rolling windows, persistence, and defrost benign-context handling are documented in the manuscript.
- [x] **Metrics and confidence intervals:** Metric definitions and 1,000-resample bootstrap confidence intervals over five seed-level aggregates are documented.
- [x] **Statistical limitations:** Five independent seeds and exploratory Wilcoxon tests (effective nonzero pairs n_eff = 15–18) are disclosed.
- [x] **Figures and tables:** Tables I–V and Figures 1–3 are included in the manuscript source and mapped in the figure/table register.
- [x] **References:** Seven references are listed in the manuscript and separately documented in the reference verification report.
- [x] **Simulation scope:** The paper discloses the software Digital Twin scope and absence of physical/live ICS validation.
- [x] **Preservation:** The earlier Phase 1–7 artifacts and original Phase 8 result directories are retained.

## Publication packaging

- [x] Final manuscript source exists at `FINAL_IEEE_MANUSCRIPT.md`.
- [x] Figure/table register uses repository-relative paths.
- [ ] Final PDF export: pending. The PDF must be regenerated from the current final Markdown source, visually inspected page by page, and checked for correct figures, tables, references, headers, and pagination before submission.
- [ ] External venue formatting and author instructions: pending selection of a specific conference or journal.
- [ ] Independent peer review/publication: not yet claimed or completed.

## Release readiness

- [ ] Re-run the complete test suite in a clean environment and record the exact environment/version details.
- [ ] Confirm MQTT password file is absent from the tracked tree and rotate any reused or still-active credentials.
- [ ] Review repository history for credential exposure; removal from the latest tree does not erase earlier Git history.
- [ ] Create a versioned GitHub release only after the above checks.
- [ ] Archive the release on Zenodo and add a DOI only after Zenodo confirms the archive.

