"""Phase 4 experimental evaluation pipeline with strict train/val/test separation.

Data Split Protocol (Zero Leakage):
- Training (normal only): S0_normal, seed=42
- Threshold calibration (normal only): S0_normal, seed=101
- Held-out evaluation (all 6 scenarios): seed=202
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import psutil

from src.detection.fusion import correlate_alerts
from src.detection.network_detector import NetworkAnomalyDetector
from src.detection.process_detector import ProcessAwareDetector
from src.experiments.plots import generate_phase4_plots
from src.experiments.scenario_runner import CONFIG_PROFILES, run_single_scenario
from src.simulator.refrigeration import load_simulation_config


def train_and_calibrate_detectors(
    config_path: str = "configs/scenarios.yaml",
    train_seed: int = 42,
    val_seed: int = 101,
) -> Tuple[NetworkAnomalyDetector, ProcessAwareDetector]:
    """Train detectors on clean S0_normal (train_seed) and calibrate on S0_normal (val_seed)."""
    raw = load_simulation_config(config_path)
    duration = int(raw["simulation"]["duration_seconds"])
    profile = CONFIG_PROFILES["Config_B"]

    train_tel, train_net, _ = run_single_scenario(profile, "S0_normal", seed=train_seed, config_path=config_path)
    val_tel, val_net, _ = run_single_scenario(profile, "S0_normal", seed=val_seed, config_path=config_path)

    net_det = NetworkAnomalyDetector(contamination=0.01, random_state=train_seed)
    net_det.fit(train_net, duration_seconds=duration)
    net_det.calibrate_threshold(val_net, duration_seconds=duration, fpr_quantile=0.01)

    proc_det = ProcessAwareDetector(config_path=config_path, contamination=0.01, random_state=train_seed)
    proc_det.fit(train_tel)
    proc_det.calibrate_thresholds(val_tel, fpr_quantile=0.005)

    return net_det, proc_det


def _compute_tick_ground_truth(duration: int, attacks: List[Dict[str, Any]]) -> np.ndarray:
    gt = np.zeros(duration, dtype=bool)
    for atk in attacks:
        s = max(1, int(atk["start_tick"]))
        e = min(duration, int(atk["end_tick"]))
        gt[s - 1 : e] = True
    return gt


def evaluate_configuration(
    config_name: str,
    scenario_ids: List[str],
    eval_seed: int,
    config_path: str,
    net_det: Optional[NetworkAnomalyDetector],
    proc_det: Optional[ProcessAwareDetector],
) -> Dict[str, Any]:
    """Run all scenarios for one configuration on eval_seed and measure metrics + overhead."""
    raw = load_simulation_config(config_path)
    duration = int(raw["simulation"]["duration_seconds"])
    profile = CONFIG_PROFILES[config_name]

    proc = psutil.Process(os.getpid())
    cpu_start = proc.cpu_times()
    wall_start = time.perf_counter()
    peak_rss_bytes = proc.memory_info().rss

    tp = fp = tn = fn = 0
    attack_records: List[Dict[str, Any]] = []
    incident_records: List[Dict[str, Any]] = []
    alert_frames: List[pd.DataFrame] = []

    for sc_id in scenario_ids:
        attacks = list(raw["scenarios"][sc_id].get("attacks", []))
        tel_df, net_df, outcomes = run_single_scenario(
            profile, sc_id, seed=eval_seed, config_path=config_path
        )
        peak_rss_bytes = max(peak_rss_bytes, proc.memory_info().rss)

        gt_ticks = _compute_tick_ground_truth(duration, attacks)

        if profile.anomaly_detection_enabled and net_det is not None and proc_det is not None:
            net_feats, _ = net_det.detect(net_df, duration_seconds=duration)
            proc_feats, _ = proc_det.detect(tel_df)
            fused_df, incidents = correlate_alerts(net_feats, proc_feats, merge_gap_ticks=5)
            pred_ticks = fused_df["fused_anomaly"].to_numpy(dtype=bool)
            peak_rss_bytes = max(peak_rss_bytes, proc.memory_info().rss)
        else:
            fused_df = pd.DataFrame(
                {
                    "tick": np.arange(1, duration + 1),
                    "ts": np.arange(1, duration + 1, dtype=float),
                    "net_anomaly": False,
                    "proc_anomaly": False,
                    "fused_anomaly": False,
                    "attribution": "NONE",
                    "proc_zones": "",
                    "reason": "",
                }
            )
            incidents = []
            pred_ticks = np.zeros(duration, dtype=bool)

        fused_df["config_name"] = config_name
        fused_df["scenario_id"] = sc_id
        fused_df["seed"] = eval_seed
        alert_frames.append(fused_df)

        for inc in incidents:
            incident_records.append(
                {
                    "config_name": config_name,
                    "scenario_id": sc_id,
                    "seed": eval_seed,
                    **inc.to_dict(),
                }
            )

        tp += int(np.sum(pred_ticks & gt_ticks))
        fp += int(np.sum(pred_ticks & ~gt_ticks))
        tn += int(np.sum(~pred_ticks & ~gt_ticks))
        fn += int(np.sum(~pred_ticks & gt_ticks))

        for out in outcomes:
            s_idx = out.start_tick - 1
            e_idx = out.end_tick
            window_preds = pred_ticks[s_idx:e_idx]
            detected = bool(np.any(window_preds))
            if detected:
                first_rel = int(np.argmax(window_preds))
                latency_s: Optional[float] = float(first_rel)
                window_attrs = fused_df.iloc[s_idx:e_idx].loc[window_preds, "attribution"]
                if "BOTH" in window_attrs.values or (
                    "NETWORK" in window_attrs.values and "PROCESS" in window_attrs.values
                ):
                    attr = "BOTH"
                elif "NETWORK" in window_attrs.values:
                    attr = "NETWORK"
                else:
                    attr = "PROCESS"
            else:
                latency_s = None
                attr = "NONE"

            attack_records.append(
                {
                    **out.to_dict(),
                    "detected": detected,
                    "detection_latency_s": latency_s,
                    "attribution": attr,
                }
            )

    wall_elapsed = time.perf_counter() - wall_start
    cpu_end = proc.cpu_times()
    cpu_time_s = (cpu_end.user - cpu_start.user) + (cpu_end.system - cpu_start.system)
    cpu_pct = (cpu_time_s / wall_elapsed * 100.0) if wall_elapsed > 0 else 0.0

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (tp + fn) if (tp + fn) > 0 else 0.0

    total_attacks = len(attack_records)
    successful_attacks = sum(1 for a in attack_records if a["successful"])
    asr = successful_attacks / total_attacks if total_attacks > 0 else 0.0
    latencies = [a["detection_latency_s"] for a in attack_records if a["detection_latency_s"] is not None]
    mean_latency = float(np.mean(latencies)) if latencies else None

    return {
        "summary": {
            "config_name": config_name,
            "eval_seed": eval_seed,
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "fpr": round(fpr, 4),
            "fnr": round(fnr, 4),
            "attack_success_rate": round(asr, 4),
            "attacks_detected": sum(1 for a in attack_records if a["detected"]),
            "total_attacks": total_attacks,
            "mean_detection_latency_s": round(mean_latency, 3) if mean_latency is not None else None,
            "incident_count": len(incident_records),
            "wall_time_s": round(wall_elapsed, 4),
            "cpu_time_s": round(cpu_time_s, 4),
            "cpu_util_pct": round(cpu_pct, 2),
            "peak_rss_mb": round(peak_rss_bytes / (1024 * 1024), 2),
        },
        "attacks": attack_records,
        "incidents": incident_records,
        "alerts_df": pd.concat(alert_frames, ignore_index=True),
    }


def run_phase4_evaluation(
    config_path: str = "configs/scenarios.yaml",
    output_dir: str = "results/phase4",
    train_seed: int = 42,
    val_seed: int = 101,
    eval_seed: int = 202,
) -> Dict[str, Any]:
    """Run full Phase 4 training, calibration, held-out evaluation, and export."""
    raw = load_simulation_config(config_path)
    scenario_ids = list(raw["scenarios"].keys())

    net_det, proc_det = train_and_calibrate_detectors(
        config_path=config_path, train_seed=train_seed, val_seed=val_seed
    )

    config_summaries: List[Dict[str, Any]] = []
    all_attacks: List[Dict[str, Any]] = []
    all_incidents: List[Dict[str, Any]] = []
    all_alerts: List[pd.DataFrame] = []

    for cfg_name in ("Baseline", "Config_A", "Config_B"):
        res = evaluate_configuration(
            config_name=cfg_name,
            scenario_ids=scenario_ids,
            eval_seed=eval_seed,
            config_path=config_path,
            net_det=net_det if cfg_name == "Config_B" else None,
            proc_det=proc_det if cfg_name == "Config_B" else None,
        )
        config_summaries.append(res["summary"])
        all_attacks.extend(res["attacks"])
        all_incidents.extend(res["incidents"])
        all_alerts.append(res["alerts_df"])

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    config_df = pd.DataFrame(config_summaries)
    attack_df = pd.DataFrame(all_attacks)
    incident_df = pd.DataFrame(all_incidents)
    alerts_df = pd.concat(all_alerts, ignore_index=True)
    cm_df = config_df[["config_name", "tp", "fp", "tn", "fn"]]

    config_df.to_csv(out / "phase4_config_comparison.csv", index=False)
    attack_df.to_csv(out / "phase4_attack_wise_results.csv", index=False)
    incident_df.to_csv(out / "phase4_incidents.csv", index=False)
    alerts_df.to_csv(out / "phase4_alerts.csv", index=False)
    cm_df.to_csv(out / "phase4_confusion_matrices.csv", index=False)

    summary_payload = {
        "split_protocol": {
            "train_normal_seed": train_seed,
            "val_threshold_seed": val_seed,
            "heldout_eval_seed": eval_seed,
        },
        "thresholds": {
            "network_iforest_threshold": net_det.threshold,
            "process_iforest_thresholds": proc_det.thresholds,
        },
        "configurations": config_summaries,
    }
    (out / "phase4_summary.json").write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    generate_phase4_plots(config_df, attack_df, cm_df, output_dir=out / "plots")
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 4 anomaly detection evaluation.")
    parser.add_argument("--config", type=str, default="configs/scenarios.yaml")
    parser.add_argument("--output-dir", type=str, default="results/phase4")
    args = parser.parse_args()

    summary = run_phase4_evaluation(config_path=args.config, output_dir=args.output_dir)
    print("Phase 4 evaluation complete.")
    print(pd.DataFrame(summary["configurations"]).to_string(index=False))


if __name__ == "__main__":
    main()
