# Usage and Reproduction Guide

> **Safety scope:** This is an isolated, software-based Digital Twin research prototype. It is not production-ready industrial control software. Do not connect it to live refrigeration equipment, operational technology networks, or supermarket infrastructure.

## 1. Requirements

- Python 3.11 or later
- Windows PowerShell, Linux shell, or macOS terminal
- Docker Engine/Desktop with Docker Compose only for the MQTT broker testbed

## 2. Python environment

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 3. Automated tests

Run from the repository root:

```bash
python -m pytest -v
```

The project test suite covers the simulator, attack/scenario logic, communications/security controls, detectors, dashboard/reporting, and Phase 8 framework.

## 4. Run the normal-operation Digital Twin

```bash
python -m src.simulator.run_sim --duration 600 --seed 42 --output results/sample_normal_telemetry.csv
```

This generates a 600-second, three-zone normal-operation telemetry sample.

## 5. Earlier experiment stages

Phase 3 controlled attack simulation:

```bash
python -m src.experiments.scenario_runner --output-dir results/phase3
```

Phase 4 detection evaluation:

```bash
python -m src.experiments.evaluate_phase4 --output-dir results/phase4
```

The Phase 4 protocol uses normal-operation seed 42 for training, seed 101 for threshold calibration, and seed 202 for held-out evaluation.

## 6. Final Phase 8 five-seed evaluation

The final experiment uses `configs/scenarios_v2.yaml`, normal-operation training seed 42, validation/calibration seed 101, and held-out seeds 202, 303, 404, 505, and 606.

```bash
python -m src.experiments.evaluate_phase8 --config configs/scenarios_v2.yaml --output-dir results/phase8_reproduced
```

Use a new output directory such as `results/phase8_reproduced` to preserve the committed final evidence in `results/phase8_final/`. The evaluation is computationally heavier than the earlier phases. Compare regenerated outputs with the committed final reports before drawing conclusions; differences may arise from software versions or environment variation.

## 7. Launch the Streamlit dashboard

```bash
python -m streamlit run src/dashboard/app.py
```

Open the local address printed by Streamlit (normally `http://localhost:8501`). The dashboard is a local research visualization, not an operational monitoring interface.

## 8. Optional MQTT broker testbed

The Docker Compose configuration defines baseline and segmented Mosquitto broker profiles. The segmented profile requires a **local, untracked** password file at `docker/mosquitto/passwd`. It is intentionally excluded from version control because credentials and password hashes must not be committed.

### Create local test credentials

From the repository root, create the file using the official Mosquitto container. The first command creates the password file; subsequent commands add users. Each command prompts for a password interactively:

```powershell
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c /mosquitto/config/passwd sensor_dairy
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd sensor_frozen
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd sensor_produce
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd controller
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd hmi_local
docker run --rm -it -v "${PWD}/docker/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd remote_maint
```

Use unique, disposable passwords for this local research testbed. Do not reuse personal, university, or production credentials. Keep the generated `passwd` file out of Git.

Start the baseline broker:

```powershell
docker compose --profile baseline up -d
```

Start the segmented broker (after creating the local password file):

```powershell
docker compose --profile segmented up -d
```

Stop the services:

```powershell
docker compose --profile baseline --profile segmented down
```

The secure broker has no host port mapping and is intended to be reached only from its configured Docker networks. This lab configuration is not a substitute for a production OT security architecture.

## 9. Evidence and interpretation

The final held-out outputs are stored in `results/phase8_final/`, including configuration comparisons, confidence intervals, ground truth, response logs, risk decisions, resilience metrics, statistical tests, and plots.

Important interpretation notes:

- The aggregate ASR denominator is 55 evaluated attack outcomes: 50 thermal outcomes and 5 flooding outcomes. The flooding success criterion differs from the thermal physical-breach criterion.
- C3's ASR of 0.1818 represents pre-containment physical breaches in A6 and A8. The evaluation does not calculate a separate post-containment evasion-rate metric.
- Event-level detection and tick-level F1 are different measures. Early containment can produce event detection while reducing tick-level recall over the remainder of a scheduled attack window.
- The five-seed statistical comparisons are exploratory and should not be treated as broad population-level confirmation.
- The framework is evaluated only in software simulation; no live refrigeration or physical ICS validation is claimed.
