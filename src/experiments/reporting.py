"""Audited metric reporting and safe data-loading helpers for Phase 5."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.simulator.refrigeration import load_simulation_config


def load_csv_safe(path: Path | str) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """Load a CSV file safely, returning (df, error_message)."""
    p = Path(path)
    if not p.exists():
        return None, f"Missing file: {p}"
    try:
        df = pd.read_csv(p)
        if df.empty:
            return df, f"Empty CSV file: {p}"
        return df, None
    except Exception as exc:
        return None, f"Malformed CSV ({p}): {exc}"


def load_json_safe(path: Path | str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Load a JSON file safely, returning (data, error_message)."""
    p = Path(path)
    if not p.exists():
        return None, f"Missing file: {p}"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None, f"Expected JSON object in {p}"
        return data, None
    except Exception as exc:
        return None, f"Malformed JSON ({p}): {exc}"


def build_audited_comparison(
    phase4_dir: Path | str = "results/phase4",
    scenarios_config: Path | str = "configs/scenarios.yaml",
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, int], List[str]]:
    """Build audited tick-level and event-level comparison tables.

    Detector-specific metrics are set to None for configurations without
    anomaly detection (Baseline, Config_A) rather than reporting 0.0.
    """
    errors: List[str] = []
    base = Path(phase4_dir)

    cfg_df, err1 = load_csv_safe(base / "phase4_config_comparison.csv")
    atk_df, err2 = load_csv_safe(base / "phase4_attack_wise_results.csv")
    alerts_df, err3 = load_csv_safe(base / "phase4_alerts.csv")
    for err in (err1, err2, err3):
        if err:
            errors.append(err)

    if cfg_df is None or atk_df is None:
        return pd.DataFrame(), pd.DataFrame(), {}, errors

    audited_rows: List[Dict[str, Any]] = []
    for _, row in cfg_df.iterrows():
        cname = str(row["config_name"])
        has_detector = cname == "Config_B"

        cm_total = int(row["tp"]) + int(row["fp"]) + int(row["tn"]) + int(row["fn"])
        if cm_total <= 0:
            errors.append(f"Invalid confusion matrix total for {cname}: {cm_total}")

        c_atks = atk_df[atk_df["config_name"] == cname]
        ev_total = int(len(c_atks))
        ev_detected = int(c_atks["detected"].sum()) if has_detector and ev_total > 0 else None
        ev_det_rate = (
            round(ev_detected / ev_total, 4) if (has_detector and ev_detected is not None and ev_total > 0) else None
        )

        audited_rows.append(
            {
                "config_name": cname,
                "detector_enabled": has_detector,
                "attack_success_rate": float(row["attack_success_rate"]),
                # Event-level detection metrics
                "events_total": ev_total,
                "events_detected": ev_detected,
                "event_detection_rate": ev_det_rate,
                "mean_event_latency_s": (
                    float(row["mean_detection_latency_s"])
                    if has_detector and pd.notna(row["mean_detection_latency_s"])
                    else None
                ),
                # Tick-level detection metrics (N/A when no detector is active)
                "tick_tp": int(row["tp"]) if has_detector else None,
                "tick_fp": int(row["fp"]) if has_detector else None,
                "tick_tn": int(row["tn"]) if has_detector else None,
                "tick_fn": int(row["fn"]) if has_detector else None,
                "tick_precision": float(row["precision"]) if has_detector else None,
                "tick_recall": float(row["recall"]) if has_detector else None,
                "tick_f1": float(row["f1_score"]) if has_detector else None,
                "tick_fpr": float(row["fpr"]) if has_detector else None,
                "tick_fnr": float(row["fnr"]) if has_detector else None,
                # Overhead
                "wall_time_s": float(row["wall_time_s"]),
                "cpu_time_s": float(row["cpu_time_s"]),
                "peak_rss_mb": float(row["peak_rss_mb"]),
            }
        )

    fp_breakdown: Dict[str, int] = {}
    if alerts_df is not None and Path(scenarios_config).exists():
        raw = load_simulation_config(scenarios_config)
        b_alerts = alerts_df[alerts_df["config_name"] == "Config_B"]
        for sc_id, sc_df in b_alerts.groupby("scenario_id"):
            attacks = raw["scenarios"].get(str(sc_id), {}).get("attacks", [])
            gt = set()
            for a in attacks:
                gt.update(range(int(a["start_tick"]), int(a["end_tick"]) + 1))
            fps = sc_df[sc_df["fused_anomaly"] & (~sc_df["tick"].isin(gt))]
            fp_breakdown[str(sc_id)] = int(len(fps))

    return pd.DataFrame(audited_rows), atk_df, fp_breakdown, errors
