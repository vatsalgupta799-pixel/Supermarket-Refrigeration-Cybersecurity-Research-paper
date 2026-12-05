"""Tests for Phase 4 network/process anomaly detection, fusion, and zero-leakage."""

from __future__ import annotations

import numpy as np

from src.detection.fusion import correlate_alerts
from src.experiments.evaluate_phase4 import evaluate_configuration, train_and_calibrate_detectors
from src.experiments.scenario_runner import CONFIG_PROFILES, run_single_scenario


def test_normal_traffic_low_false_alarm_rate() -> None:
    net_det, proc_det = train_and_calibrate_detectors(train_seed=42, val_seed=101)
    tel_df, net_df, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S0_normal", seed=202)

    net_feats, _ = net_det.detect(net_df, duration_seconds=600)
    proc_feats, _ = proc_det.detect(tel_df)
    fused_df, _ = correlate_alerts(net_feats, proc_feats)

    fpr = float(fused_df["fused_anomaly"].mean())
    assert fpr < 0.05, f"FPR on held-out normal S0 was too high: {fpr:.4f}"


def test_network_anomaly_detection_on_flooding_and_unauth() -> None:
    net_det, _ = train_and_calibrate_detectors(train_seed=42, val_seed=101)

    _, net_s1, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S1_unauth_cmd", seed=202)
    feats_s1, alerts_s1 = net_det.detect(net_s1, duration_seconds=600)
    assert len(alerts_s1) > 0
    assert feats_s1.loc[feats_s1["tick"].between(120, 150), "net_anomaly"].any()

    _, net_s4, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S4_flooding", seed=202)
    feats_s4, alerts_s4 = net_det.detect(net_s4, duration_seconds=600)
    assert len(alerts_s4) > 0
    assert feats_s4.loc[feats_s4["tick"].between(200, 260), "net_anomaly"].any()


def test_sensor_spoofing_and_compromised_credential_detection() -> None:
    _, proc_det = train_and_calibrate_detectors(train_seed=42, val_seed=101)

    # S3: Sensor spoofing (A4)
    tel_s3, _, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S3_sensor_spoof", seed=202)
    feats_s3, _ = proc_det.detect(tel_s3)
    assert feats_s3.loc[feats_s3["tick"].between(150, 350), "proc_anomaly"].any()

    # S2b: Compromised authorized hmi_local credential (A2)
    tel_s2b, _, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S2b_compromised_cred_tamper", seed=202)
    feats_s2b, _ = proc_det.detect(tel_s2b)
    assert feats_s2b.loc[feats_s2b["tick"].between(180, 360), "proc_anomaly"].any()


def test_no_future_data_or_ground_truth_leakage() -> None:
    net_det, proc_det = train_and_calibrate_detectors(train_seed=42, val_seed=101)
    tel_df, net_df, _ = run_single_scenario(CONFIG_PROFILES["Config_B"], "S0_normal", seed=202)

    # 1. Corrupting physical_temp_c to NaN must NOT affect ProcessAwareDetector
    tel_no_gt = tel_df.copy()
    tel_no_gt["physical_temp_c"] = np.nan
    f1, _ = proc_det.detect(tel_df)
    f2, _ = proc_det.detect(tel_no_gt)
    assert f1["proc_anomaly"].equals(f2["proc_anomaly"])
    assert np.allclose(f1["proc_score"], f2["proc_score"])

    # 2. Mutating future telemetry/network events (tick > 100) must NOT alter ticks <= 100
    tel_mut = tel_df.copy()
    tel_mut.loc[tel_mut["tick"] > 100, "reported_temp_c"] = 99.0
    f_mut, _ = proc_det.detect(tel_mut)
    assert f1.loc[f1["tick"] <= 100, "proc_anomaly"].equals(
        f_mut.loc[f_mut["tick"] <= 100, "proc_anomaly"]
    )

    net_mut = net_df.copy()
    net_mut.loc[net_mut["ts"] > 100.0, "action"] = "auth_failure"
    n1, _ = net_det.detect(net_df, duration_seconds=600)
    n_mut, _ = net_det.detect(net_mut, duration_seconds=600)
    assert n1.loc[n1["tick"] <= 100, "net_anomaly"].equals(
        n_mut.loc[n_mut["tick"] <= 100, "net_anomaly"]
    )


def test_fusion_incident_correlation_and_reproducibility() -> None:
    net_det, proc_det = train_and_calibrate_detectors(train_seed=42, val_seed=101)
    scenarios = ["S0_normal", "S1_unauth_cmd", "S2b_compromised_cred_tamper", "S3_sensor_spoof"]

    res1 = evaluate_configuration("Config_B", scenarios, 202, "configs/scenarios.yaml", net_det, proc_det)
    res2 = evaluate_configuration("Config_B", scenarios, 202, "configs/scenarios.yaml", net_det, proc_det)

    assert res1["summary"]["tp"] == res2["summary"]["tp"]
    assert res1["summary"]["fp"] == res2["summary"]["fp"]
    assert res1["summary"]["incident_count"] == res2["summary"]["incident_count"]
    assert res1["summary"]["incident_count"] < res1["summary"]["tp"] + res1["summary"]["fp"]
