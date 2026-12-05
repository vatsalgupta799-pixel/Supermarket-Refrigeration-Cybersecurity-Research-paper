"""Tests for Phase 3 controlled attack simulation (A1-A5) and ground-truth logging."""

from __future__ import annotations

import pandas as pd

from src.experiments.scenario_runner import CONFIG_PROFILES, run_single_scenario


def test_a1_and_a3_succeed_in_baseline_blocked_in_config_a() -> None:
    _, _, gt_base = run_single_scenario(CONFIG_PROFILES["Baseline"], "S1_unauth_cmd", seed=42)
    _, _, gt_a = run_single_scenario(CONFIG_PROFILES["Config_A"], "S1_unauth_cmd", seed=42)

    by_id_base = {o.attack_id: o for o in gt_base}
    by_id_a = {o.attack_id: o for o in gt_a}

    assert by_id_base["A1"].accepted > 0
    assert by_id_base["A3"].accepted > 0
    assert by_id_base["A3"].safe_range_breached is True
    assert by_id_base["A3"].successful is True

    assert by_id_a["A1"].accepted == 0
    assert by_id_a["A1"].blocked == by_id_a["A1"].attempted
    assert by_id_a["A3"].accepted == 0
    assert by_id_a["A3"].blocked == by_id_a["A3"].attempted
    assert by_id_a["A3"].safe_range_breached is False
    assert by_id_a["A3"].successful is False


def test_a2_remote_vs_compromised_hmi_credentials() -> None:
    # Remote A2 blocked by gateway in Config_A
    _, _, gt_remote_base = run_single_scenario(CONFIG_PROFILES["Baseline"], "S2_setpoint_tamper", seed=42)
    _, _, gt_remote_a = run_single_scenario(CONFIG_PROFILES["Config_A"], "S2_setpoint_tamper", seed=42)

    assert gt_remote_base[0].accepted == 1
    assert gt_remote_base[0].safe_range_breached is True
    assert gt_remote_a[0].accepted == 0
    assert gt_remote_a[0].blocked == 1
    assert gt_remote_a[0].safe_range_breached is False

    # Compromised authorized hmi_local credential bypasses preventive network controls in Config_A
    _, _, gt_comp_a = run_single_scenario(CONFIG_PROFILES["Config_A"], "S2b_compromised_cred_tamper", seed=42)
    assert gt_comp_a[0].accepted == 1
    assert gt_comp_a[0].safe_range_breached is True
    assert gt_comp_a[0].successful is True


def test_a4_sensor_spoofing_independent_physical_ground_truth() -> None:
    tel_df, _, gt = run_single_scenario(CONFIG_PROFILES["Config_A"], "S3_sensor_spoof", seed=42)
    assert gt[0].attack_id == "A4"
    assert gt[0].safe_range_breached is True
    assert gt[0].max_physical_temp_c > -15.0

    spoof_rows = tel_df[(tel_df["zone_id"] == "frozen_meat") & (tel_df["tick"].between(150, 350))]
    assert (spoof_rows["reported_temp_c"] == -18.0).all()
    assert (spoof_rows["is_spoofed"]).all()
    assert spoof_rows["physical_temp_c"].max() > -15.0


def test_a5_flooding_accepted_in_baseline_rate_limited_in_config_a() -> None:
    _, _, gt_base = run_single_scenario(CONFIG_PROFILES["Baseline"], "S4_flooding", seed=42)
    _, _, gt_a = run_single_scenario(CONFIG_PROFILES["Config_A"], "S4_flooding", seed=42)

    assert gt_base[0].attempted > 100
    assert gt_base[0].accepted == gt_base[0].attempted
    assert gt_base[0].successful is True

    assert gt_a[0].blocked > gt_a[0].accepted
    assert gt_a[0].successful is False


def test_reproducibility_identical_seeds_across_configs() -> None:
    tel1, _, gt1 = run_single_scenario(CONFIG_PROFILES["Baseline"], "S1_unauth_cmd", seed=101)
    tel2, _, gt2 = run_single_scenario(CONFIG_PROFILES["Baseline"], "S1_unauth_cmd", seed=101)
    pd.testing.assert_frame_equal(tel1, tel2)
    assert [o.to_dict() for o in gt1] == [o.to_dict() for o in gt2]
