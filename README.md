# An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems

[![Research prototype](https://img.shields.io/badge/status-research%20prototype-blue)]()
[![Scope](https://img.shields.io/badge/testbed-software%20Digital%20Twin-orange)]()

A reproducible, software-based Digital Twin study evaluating preventive network controls, hybrid network/process anomaly detection, explainable risk assessment, and simulated containment for connected supermarket refrigeration environments.

> **Scope and safety notice:** This repository contains an academic research prototype and an isolated software simulation. It is not production-ready industrial control software. Do not deploy it to live refrigeration equipment, operational technology networks, or supermarket infrastructure.

## Research contribution

The framework follows a closed-loop **Detect → Explain → Prioritize → Adapt → Recover** approach. It models three temperature-controlled zones—Chilled Dairy, Frozen Meat, and Fresh Produce—and evaluates security controls under controlled normal, attack, and fault scenarios.

The study compares four configurations:

| Configuration | Description |
|---|---|
| **C0 — Baseline** | Unprotected baseline environment |
| **C1 — Preventive controls** | Network segmentation, MQTT authentication/ACLs, and restricted gateway access |
| **C2 — Hybrid detection** | C1 plus network- and process-aware anomaly detection |
| **C3 — Risk-adaptive response** | C2 plus on-demand explainability, transparent risk scoring, and simulated safe-mode containment |

### Main experimental findings

The final five-seed held-out evaluation uses seeds `202, 303, 404, 505, 606`, 15 scenarios, 55 evaluated attack outcomes, and 45,000 simulation ticks per configuration. Training uses normal-operation seed `42`; threshold calibration uses seed `101`.

| Measure | C0 | C1 | C2 | C3 |
|---|---:|---:|---:|---:|
| Aggregate attack success rate | 0.8182 | 0.4545 | 0.4545 | 0.1818 |
| Safety violation duration (s) | 1576.0 | 744.2 | 744.2 | 249.4 |
| Maximum temperature deviation (°C) | 7.927 | 4.546 | 4.546 | 2.963 |
| Recovery time (s) | 226.60 | 123.32 | 123.32 | 49.32 |
| Equipment availability | 1.0000 | 1.0000 | 1.0000 | 0.9997 |

C2 achieved 1.0000 event detection across the 55 evaluated attack windows, with tick-level F1 of 0.6378 and tick-level false-positive rate of 0.0649. C3's tick-level F1 is 0.3310; event-level detection and tick-level classification are different measures, and early containment truncates positive attack-window predictions.

C3's aggregate ASR of 0.1818 represents **pre-containment physical breaches** in A6 and A8. It must not be interpreted as a measured post-containment evasion rate. The evaluation code does not calculate a separate post-containment evasion metric. One post-defrost recovery false containment occurred in a non-attack fault scenario (seed 505, tick 253). C3 also has substantially higher runtime than C2 (7.5986 ms/tick versus 0.4385 ms/tick).

These are simulation results, not field measurements. Statistical comparisons use five independent seeds and are reported as exploratory evidence, not broad population-level proof.

## Repository structure

```text
.
├── Literature-Review/          # Literature analysis and research framing
├── advanced_research/          # Research gaps, contribution, design and methodology
├── configs/                    # Simulation scenarios and configuration
├── docker/                     # Isolated Mosquitto MQTT testbed configuration
├── paper/
│   ├── 01_IEEE_Manuscript.md    # Earlier manuscript working copy
│   ├── final_submission/        # Final manuscript source and submission records
│   └── figures/                 # Manuscript figures
├── results/
│   ├── phase3/                  # Attack simulation outputs
│   ├── phase4/                  # Detection evaluation outputs
│   ├── phase5/                  # Dashboard/reporting outputs
│   ├── phase8/                  # Original Phase 8 outputs
│   ├── phase8_remediation/      # Remediation evaluation outputs
│   └── phase8_final/            # Final five-seed results and plots
├── src/
│   ├── attacks/                 # Controlled attack injection
│   ├── comms/                   # MQTT schemas and message bus
│   ├── dashboard/               # Streamlit monitoring dashboard
│   ├── detection/               # Network/process detectors, fusion and XAI
│   ├── experiments/             # Scenario runners and evaluations
│   ├── security/                # Authentication, gateway, risk and response
│   └── simulator/               # Refrigeration Digital Twin
├── tests/                       # Automated tests
├── requirements.txt
└── USAGE.md                     # Setup and reproduction instructions
```

## Quick start

Requirements: Python 3.11 or later. For the MQTT integration testbed, Docker Engine/Desktop with Docker Compose is also required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -v
```

See [USAGE.md](USAGE.md) for simulator, Phase 8 evaluation, dashboard, and MQTT testbed instructions.

## Key research documents

- [Final IEEE-style manuscript source](paper/final_submission/FINAL_IEEE_MANUSCRIPT.md)
- [Final technical consistency report](paper/final_submission/FINAL_TECHNICAL_CONSISTENCY_REPORT.md)
- [Submission checklist](paper/final_submission/FINAL_SUBMISSION_CHECKLIST.md)
- [Figure and table register](paper/final_submission/FINAL_FIGURE_TABLE_REGISTER.md)
- [Reference list and verification report](paper/final_submission/FINAL_REFERENCE_LIST.md)
- [Phase 8 final experimental report](PHASE8_FINAL_EXPERIMENTAL_REPORT.md)
- [Phase 8 final approval audit](results/phase8_final/FINAL_APPROVAL_AUDIT.md)
- [Limitations and unresolved issues](paper/06_Limitations_and_Unresolved_Issues.md)

## Reproducibility

The final evaluation is defined by `configs/scenarios_v2.yaml` and implemented in `src/experiments/evaluate_phase8.py`. The committed `results/phase8_final/` directory contains the reported final outputs, summary tables, response logs, statistical results, and plots. Follow the commands in [USAGE.md](USAGE.md) to regenerate results; regeneration may take several minutes and will overwrite files in the selected output directory.

## Limitations

- The Digital Twin is a simplified software model; it does not validate real refrigeration plant dynamics or physical equipment.
- Attack and fault behaviours are simulated and do not represent an exhaustive threat model.
- Only five independent held-out seeds are used; statistical tests are exploratory.
- A6 and A8 exhibit physical safety breaches before C3 containment.
- A post-defrost recovery false containment remains in one non-attack fault run.
- C3 has approximately 17.3× the per-tick CPU cost of C2 in the reported evaluation.
- SHAP TreeExplainer was used in the five-seed evaluation for the Isolation Forest path; permutation perturbation is unit-tested but was not used in that held-out evaluation.

## Citation and use

If you use this repository in academic work, cite the manuscript source and identify the exact repository release or commit you used. A DOI or peer-reviewed publication should only be added after the corresponding archive or venue record exists.

## Research integrity

Results are reported with their denominators, simulation scope, and limitations. Do not describe this work as a physical deployment, production security validation, or peer-reviewed publication unless independent evidence supports that claim.

## Research Publication

This research has been published as a preprint on Zenodo.

**Title:** An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems

| Field | Details |
|---|---|
| Author | Vatsal Gupta |
| Year | 2026 |
| Publication Type | Research Preprint |
| Repository | [GitHub Repository](https://github.com/vatsalgupta799-pixel/Supermarket-Refrigeration-Cybersecurity-Research-paper) |
| DOI | [10.5281/zenodo.24860106](https://doi.org/10.5281/zenodo.24860106) |

**Citation:**

Gupta, V. (2026). *An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems.* Zenodo. https://doi.org/10.5281/zenodo.24860106
