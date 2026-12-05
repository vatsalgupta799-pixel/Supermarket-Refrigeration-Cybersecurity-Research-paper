"""Tests for Phase 5 audited reporting, graceful error handling, and Streamlit app."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.experiments.reporting import (
    build_audited_comparison,
    load_csv_safe,
    load_json_safe,
)


def test_audited_comparison_separates_metrics_and_na_for_non_detectors() -> None:
    audited_df, atk_df, fp_breakdown, errors = build_audited_comparison("results/phase4", "configs/scenarios.yaml")
    assert not errors
    assert len(audited_df) == 3
    assert len(atk_df) == 18

    base_row = audited_df[audited_df["config_name"] == "Baseline"].iloc[0]
    a_row = audited_df[audited_df["config_name"] == "Config_A"].iloc[0]
    b_row = audited_df[audited_df["config_name"] == "Config_B"].iloc[0]

    # Non-detector configs must report NaN/None for detector metrics
    assert bool(base_row["detector_enabled"]) is False
    assert pd.isna(base_row["tick_precision"])
    assert pd.isna(base_row["event_detection_rate"])
    assert bool(a_row["detector_enabled"]) is False
    assert pd.isna(a_row["tick_recall"])
    assert pd.isna(a_row["mean_event_latency_s"])

    # Config_B has valid tick-level and event-level metrics
    assert bool(b_row["detector_enabled"]) is True
    assert int(b_row["tick_tp"] + b_row["tick_fp"] + b_row["tick_tn"] + b_row["tick_fn"]) == 3600
    assert int(b_row["events_detected"]) == 6
    assert float(b_row["event_detection_rate"]) == 1.0
    assert sum(fp_breakdown.values()) == int(b_row["tick_fp"]) == 224


def test_missing_and_malformed_files_handled_gracefully(tmp_path: Path) -> None:
    df_miss, err_miss = load_csv_safe(tmp_path / "does_not_exist.csv")
    assert df_miss is None and err_miss is not None

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("", encoding="utf-8")
    df_bad, err_bad = load_csv_safe(bad_csv)
    assert df_bad is None and err_bad is not None

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    data_bad, err_j = load_json_safe(bad_json)
    assert data_bad is None and err_j is not None


def test_streamlit_dashboard_renders_all_tabs_without_exception() -> None:
    app_path = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()
    assert not at.exception
    assert len(at.tabs) == 8
    assert len(at.title) >= 1


def test_export_audited_phase5_artifacts(tmp_path: Path) -> None:
    audited_df, _, fp_breakdown, _ = build_audited_comparison("results/phase4", "configs/scenarios.yaml")
    csv_text = audited_df.to_csv(index=False)
    assert "event_detection_rate" in csv_text
    assert "tick_precision" in csv_text

    payload = json.dumps({"fp_breakdown": fp_breakdown})
    parsed = json.loads(payload)
    assert sum(parsed["fp_breakdown"].values()) == 224
