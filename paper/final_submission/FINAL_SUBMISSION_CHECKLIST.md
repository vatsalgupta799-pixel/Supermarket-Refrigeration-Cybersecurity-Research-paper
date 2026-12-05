# Final Submission Checklist

## Technical and scientific consistency

- [x] **Attack count and denominator:** 10 attack families (A1–A10, with A2 and A2_HMI as separate evaluated outcomes) produce 11 outcomes per seed × 5 held-out seeds = 55 total outcomes (50 thermal, 5 flooding).
- [x] **ASR terminology:** Aggregate ASR is distinguished from thermal physical-breach ASR. C3's 0.1818 is due to pre-containment physical breaches in A6 and A8. The evaluation does not calculate a separate post-containment evasion-rate metric.
- [x] **A8 permission path:** remote_maint → RestrictedRemoteGateway → DMZ gateway identity is described consistently; the direct remote_maint broker ACL remains read-only.
- [x] **Event versus tick detection:** C2 event detection is 1.0000 across 55 evaluated attack windows, while tick-level F1 is 0.6378. C3 event detection and tick-level F1 (0.3310) are reported as distinct metrics.
- [x] **XAI scope:** SHAP TreeExplainer is used in the five-seed held-out evaluation for the Isolation Forest path. Permutation perturbation is unit-tested but not used in that held-out evaluation.
- [x] **Risk engine:** L, I, E, and C components, thresholds, rolling windows, persistence, and defrost benign-context handling are documented in the manuscript.
- [x] **Metrics and confidence intervals:** Metric definitions and 1,000-resample bootstrap confidence intervals over five seed-level aggregates are documented.
- [x] **Statistical limitations:** Five independent seeds and exploratory Wilcoxon tests (effective nonzero pairs n_eff = 15–18) are disclosed.
- [x] **Figures and tables:** Tables I–V and Figures 1–3 are included in the manuscript source and mapped in the figure/table register.
- [x] **References:** Seven references are listed in the manuscript and DOI links are supplied in the reference list.
- [x] **Simulation scope:** The paper discloses the software Digital Twin scope and absence of physical/live ICS validation.
- [x] **Preservation:** Earlier Phase 1–7 artifacts and original Phase 8 result directories are retained.

## Publication packaging

- [x] Final manuscript Markdown source exists at `FINAL_IEEE_MANUSCRIPT.md`.
- [x] Figure/table register uses repository-relative paths.
- [ ] **Final PDF export:** The current PDF is not yet verified against this exact source revision. Regenerate from the manuscript, inspect every page, and confirm all figures, tables, references, headers, and pagination before submission.
- [ ] **Venue requirements:** Select a target conference/journal and apply its current author template and formatting rules.
- [ ] **Peer review/publication:** Not yet submitted or accepted; do not imply peer review or publication.

## Repository and security validation

- [ ] **Automated CI:** GitHub Actions must complete the full test suite successfully on the final branch.
- [x] **Current-tree credential exclusion:** `docker/mosquitto/passwd` is absent from the current tree and ignored by `.gitignore`.
- [ ] **Credential rotation:** Regenerate all six MQTT test credentials locally with unique, disposable passwords. If any original password was reused or active elsewhere, change it there immediately.
- [ ] **Git history cleanup:** The old password-hash file existed in earlier commits. It remains in repository history until history is rewritten and force-pushed. This requires a coordinated history rewrite; collaborators must re-clone afterward.
- [ ] **Clean reproduction:** Run the complete suite and Phase 8 reproduction in a clean environment and record exact dependency/runtime versions.
- [ ] **Versioned release:** Create only after CI, credential-history cleanup, PDF verification, and reproduction checks.
- [ ] **Zenodo archive:** Create a DOI only after a versioned release has been archived and Zenodo confirms it.

