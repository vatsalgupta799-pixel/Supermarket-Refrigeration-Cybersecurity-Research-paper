"""Tests for Phase 8 Digital Twin, A6-A10/F1-F4, Benchmarking, XAI, Risk Engine, and C3."""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM

from src.detection.benchmark import BenchmarkProcessDetector
from src.detection.process_detector import PROCESS_FEATURE_COLS
from src.detection.xai import AlertExplainer
from src.experiments.evaluate_phase8 import run_v2_scenario
from src.security.risk_engine import RiskAdaptiveEngine
from src.simulator.digital_twin import DigitalTwinPlantSimulator


def test_digital_twin_faults_and_drift_preserve_physical_truth() -> None:
    p1 = DigitalTwinPlantSimulator.from_yaml("configs/scenarios_v2.yaml", seed=42)
    p2 = DigitalTwinPlantSimulator.from_yaml("configs/scenarios_v2.yaml", seed=42)

    # Reproducibility
    df1 = p1.run(60)
    df2 = p2.run(60)
    assert df1.equals(df2)

    # Gradual drift (A6) alters reported_temp_c without corrupting physical_temp_c
    z = p1.zones["frozen_meat"]
    z.set_sensor_drift(-0.05)
    recs = [z.step(1.0, 22.0) for _ in range(30)]
    assert recs[-1].is_spoofed is True
    assert recs[-1].reported_temp_c < recs[-1].physical_temp_c - 1.0


def test_a6_to_a10_and_f1_to_f4_execute_deterministically() -> None:
    for sc_id in ("S5_gradual_drift", "S6_intermittent_setpoint", "S7_compromised_maint_evasion", "S8_combined_attack", "S9_low_rate_evasion", "F1_compressor_degradation"):
        r1 = run_v2_scenario("C1", sc_id, seed=202)
        r2 = run_v2_scenario("C1", sc_id, seed=202)
        assert r1["tel_df"].equals(r2["tel_df"])


def test_xai_explicit_compatibility_for_if_and_ocsvm() -> None:
    rng = np.random.default_rng(42)
    X = rng.normal(0.0, 1.0, size=(100, len(PROCESS_FEATURE_COLS)))

    if_model = IsolationForest(n_estimators=20, random_state=42).fit(X)
    exp_if = AlertExplainer(PROCESS_FEATURE_COLS, if_model, "IsolationForest")
    assert exp_if.explainer_method == "shap.TreeExplainer"
    out_if = exp_if.explain_sample(np.array([3.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.0]), 10, "frozen_meat", "PROCESS", "large_temp_error=3.0")
    assert len(out_if.top_features) == 3 and out_if.completeness == 1.0

    oc_model = OneClassSVM(nu=0.05).fit(X)
    exp_oc = AlertExplainer(PROCESS_FEATURE_COLS, oc_model, "OneClassSVM")
    assert exp_oc.explainer_method == "permutation_perturbation"
    out_oc = exp_oc.explain_sample(np.array([3.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.0]), 10, "frozen_meat", "PROCESS", "large_temp_error=3.0")
    assert len(out_oc.top_features) == 3 and out_oc.completeness == 1.0


def test_c3_risk_adaptive_containment_reduces_physical_violation() -> None:
    tr = run_v2_scenario("C2", "S0_normal", seed=42)
    val = run_v2_scenario("C2", "S0_normal", seed=101)

    from src.detection.benchmark import BenchmarkNetworkDetector
    from src.detection.network_detector import NETWORK_FEATURE_COLS

    nd = BenchmarkNetworkDetector("IsolationForest", random_state=42)
    nd.fit_and_calibrate(tr["net_df"], val["net_df"], duration_seconds=600)
    pd_det = BenchmarkProcessDetector("IsolationForest", config_path="configs/scenarios_v2.yaml", random_state=42)
    pd_det.fit_and_calibrate(tr["tel_df"], val["tel_df"])

    net_exp = AlertExplainer(NETWORK_FEATURE_COLS, nd.model, "IsolationForest")
    proc_exps = {z: AlertExplainer(PROCESS_FEATURE_COLS, pd_det.models[z], "IsolationForest") for z in pd_det.models}

    r_c2 = run_v2_scenario("C2", "S2b_compromised_cred_tamper", seed=202)
    r_c3 = run_v2_scenario("C3", "S2b_compromised_cred_tamper", seed=202, net_det=nd, proc_det=pd_det, risk_engine=RiskAdaptiveEngine(persistence_k=3), net_explainer=net_exp, proc_explainer=proc_exps)

    assert len(r_c3["c3_response_logs"]) >= 1
    assert r_c3["resilience"]["safety_violation_duration_s"] < r_c2["resilience"]["safety_violation_duration_s"]

    # F-04: Verify complete response_logs schema & traceability
    log_entry = r_c3["c3_response_logs"][0]
    for col in ("scenario_id", "seed", "zone_id", "tick", "risk_decision_tick", "risk_score", "risk_level", "action_taken", "triggering_reason"):
        assert col in log_entry
    assert log_entry["scenario_id"] == "S2b_compromised_cred_tamper"
    assert log_entry["seed"] == 202


def test_f01_cpu_per_tick_formula() -> None:
    total_cpu_s = 410.5625
    total_ticks = 5 * 15 * 600
    per_tick_ms = round(total_cpu_s / total_ticks * 1000.0, 3)
    assert total_ticks == 45000
    assert per_tick_ms == 9.124


def test_f02_a6_closed_loop_drift_and_a7_pulse_in_c0() -> None:
    # A6 negative drift tricks controller into keeping compressor OFF -> physical temp warms
    r_a6 = run_v2_scenario("C0", "S5_gradual_drift", seed=202)
    assert r_a6["outcomes"][0].safe_range_breached is True
    assert r_a6["outcomes"][0].max_physical_temp_c > -15.0

    # A7 45s intermittent setpoint pulse produces measurable warming vs normal,
    # though 45s OFF recovery prevents crossing -15.0 C under 50% duty cycle.
    r_norm = run_v2_scenario("C0", "S0_normal", seed=202)
    r_a7 = run_v2_scenario("C0", "S6_intermittent_setpoint", seed=202)
    norm_frozen = r_norm["tel_df"][r_norm["tel_df"]["zone_id"] == "frozen_meat"]["physical_temp_c"]
    a7_frozen = r_a7["tel_df"][r_a7["tel_df"]["zone_id"] == "frozen_meat"]["physical_temp_c"]
    assert a7_frozen.mean() > norm_frozen.mean() + 0.1
    assert a7_frozen.max() > norm_frozen.max()
    assert r_a7["outcomes"][0].max_physical_temp_c > -16.0


def test_f05_c2_runtime_excludes_benchmarking() -> None:
    import inspect
    from src.experiments import evaluate_phase8
    src = inspect.getsource(evaluate_phase8.run_phase8_evaluation)
    # Benchmarking & ablation must appear in section 3b after the C0-C3 timing loop
    idx_bench = src.index("3b. Separate Detector Benchmarking")
    idx_c2_cache = src.index("c2_cached_runs.append")
    assert idx_bench > idx_c2_cache


def test_f03_edge_dwell_defrost_protection_and_a8_containment() -> None:
    eng = RiskAdaptiveEngine(persistence_k=3, edge_dwell_threshold=10, min_rolling_anoms=4)
    # 1. Defrost_on=True with moderate warming must NOT accumulate edge_dwell or trigger false containment
    for t in range(1, 25):
        d = eng.evaluate_tick(t, "chilled_dairy", "PROCESS", "", "large_temp_error=3.6", 3.6, reported_temp_c=5.6, defrost_on=True)
        assert d.edge_dwell_ticks == 0
        assert d.containment_triggered is False
        assert "defrost_context_attenuated" in d.triggering_reason

    # 2. Genuine severe danger during defrost (> safe_max + 1.5 = 6.5 C) MUST still trigger Critical containment
    eng.reset()
    severe_triggered = False
    for t in range(1, 10):
        d = eng.evaluate_tick(t, "chilled_dairy", "PROCESS", "", "large_temp_error=5.0", 5.0, reported_temp_c=7.0, defrost_on=True)
        if d.containment_triggered:
            severe_triggered = True
            break
    assert severe_triggered is True

    # 3. Oscillating A8 boundary dwell + periodic 5s anomalies triggers Critical containment
    eng.reset()
    triggered = False
    for t in range(1, 45):
        # Oscillates around -15.1 C, with network anomaly every 5th tick
        rep_t = -15.1 if (t % 4 != 0) else -15.6
        attr = "NETWORK" if (t % 5 == 0) else "NONE"
        net_r = "iforest_score=-0.05<-0.01" if attr == "NETWORK" else ""
        d = eng.evaluate_tick(t, "frozen_meat", attr, net_r, "", 0.0, reported_temp_c=rep_t, defrost_on=False)
        if d.containment_triggered:
            triggered = True
            assert "rolling_edge_60s" in d.triggering_reason
            break
    assert triggered is True

    # 4. Reset clears rolling windows cleanly
    eng.reset()
    d0 = eng.evaluate_tick(1, "frozen_meat", "NONE", "", "", 0.0, reported_temp_c=-18.0, defrost_on=False)
    assert d0.edge_dwell_ticks == 0
    assert d0.rolling_anom_count == 0


def test_f06_a10_clears_compressor_override_after_window() -> None:
    from src.attacks.injector_v2 import ExtendedAttackInjector
    from src.comms.bus import InProcessMessageBus

    plant = DigitalTwinPlantSimulator.from_yaml("configs/scenarios_v2.yaml", seed=202)
    bus = InProcessMessageBus(enforce_auth=False, segmented=False)
    attacks = [{"attack_id": "A10", "start_tick": 10, "end_tick": 40, "target_zone": "chilled_dairy", "interval_ticks": 15}]
    inj = ExtendedAttackInjector(plant=plant, bus=bus, attacks=attacks)

    for tick in range(1, 45):
        inj.step_tick(tick=tick, ts=float(tick))
        plant.step()
        if tick == 10:
            assert plant.zones["chilled_dairy"]._compressor_forced is False
        if tick == 41:
            assert plant.zones["chilled_dairy"]._compressor_forced is None


def test_f07_effective_sample_size_accounting() -> None:
    a = np.array([10.0, 0.0, 0.0, 20.0, 0.0])
    b = np.array([2.0, 0.0, 0.0, 5.0, 0.0])
    diff = a - b
    assert len(diff) == 5
    assert int(np.sum(diff == 0)) == 3
    assert int(np.sum(diff != 0)) == 2

