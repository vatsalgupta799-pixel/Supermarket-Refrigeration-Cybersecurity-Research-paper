"""Phase 8 experimental evaluation: C0-C3, 5-seed held-out evaluation, benchmarking, XAI, and stats."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psutil
from scipy import stats
from sklearn.metrics import average_precision_score, roc_auc_score

from src.attacks.injector_v2 import ExtendedAttackInjector
from src.comms.bus import InProcessMessageBus
from src.comms.schemas import telemetry_topic
from src.detection.benchmark import BenchmarkNetworkDetector, BenchmarkProcessDetector
from src.detection.fusion import correlate_alerts
from src.detection.network_detector import NETWORK_FEATURE_COLS
from src.detection.process_detector import PROCESS_FEATURE_COLS, _expected_delta_t
from src.detection.xai import AlertExplainer
from src.experiments.resilience import compute_resilience_metrics
from src.security.auth import DEFAULT_IDENTITIES
from src.security.gateway import RestrictedRemoteGateway
from src.security.response import SimulatedResponseController
from src.security.risk_engine import RiskAdaptiveEngine, RiskWeights
from src.simulator.digital_twin import DigitalTwinPlantSimulator
from src.simulator.refrigeration import ZoneConfig, load_simulation_config


def run_v2_scenario(
    config_name: str,
    scenario_id: str,
    seed: int,
    config_path: str = "configs/scenarios_v2.yaml",
    net_det: Optional[BenchmarkNetworkDetector] = None,
    proc_det: Optional[BenchmarkProcessDetector] = None,
    risk_engine: Optional[RiskAdaptiveEngine] = None,
    net_explainer: Optional[AlertExplainer] = None,
    proc_explainer: Optional[Dict[str, AlertExplainer]] = None,
) -> Dict[str, Any]:
    """Run one (config, scenario, seed) simulation; C3 executes online XAI + containment."""
    raw = load_simulation_config(config_path)
    duration = int(raw["simulation"]["duration_seconds"])
    sc_cfg = raw["scenarios"][scenario_id]
    attacks = list(sc_cfg.get("attacks", []))
    faults = list(sc_cfg.get("faults", []))
    zone_configs = {zid: ZoneConfig(zone_id=zid, **zdata) for zid, zdata in raw["zones"].items()}
    ambient_base = float(raw["simulation"]["ambient_temp_c"])

    enforce_auth = config_name in ("C1", "C2", "C3")
    segmented = config_name in ("C1", "C2", "C3")
    is_c3 = config_name == "C3"

    plant = DigitalTwinPlantSimulator.from_yaml(config_path=config_path, seed=seed, start_ts=0.0)
    bus = InProcessMessageBus(enforce_auth=enforce_auth, segmented=segmented, gateway=RestrictedRemoteGateway())
    for zid in plant.zones:
        ident = DEFAULT_IDENTITIES[f"sensor_{zid}"]
        bus.connect_client(ident.client_id, ident.username, ident.password, ident.network_zone, ts=0.0)

    injector = ExtendedAttackInjector(plant=plant, bus=bus, attacks=attacks)
    resp_ctrl = SimulatedResponseController(plant=plant, bus=bus) if is_c3 else None
    if risk_engine is not None:
        risk_engine.reset()

    # Causal rolling buffers for online C3 detection
    prev_temp: Dict[str, float] = {zid: z.physical_temp_c for zid, z in plant.zones.items()}
    temp_hist: Dict[str, List[float]] = {zid: [] for zid in plant.zones}
    prev_ev_idx = 0

    telemetry_rows: List[Dict[str, Any]] = []
    c3_pred_ticks = np.zeros(duration, dtype=bool)
    c3_risk_logs: List[Dict[str, Any]] = []
    c3_xai_logs: List[Dict[str, Any]] = []
    containment_ticks = 0

    for tick in range(1, duration + 1):
        ts = float(tick)
        plant.apply_faults_for_tick(tick, faults)
        injector.step_tick(tick=tick, ts=ts)
        records = plant.step()
        injector.record_post_step(tick=tick, records=records)

        for rec in records:
            row = rec.to_dict()
            row["config_name"] = config_name
            row["scenario_id"] = scenario_id
            row["seed"] = seed
            telemetry_rows.append(row)

            sensor_id = f"sensor_{rec.zone_id}"
            bus.publish(
                sensor_id,
                telemetry_topic(rec.zone_id),
                f'{{"temp_c": {rec.reported_temp_c}, "seq": {rec.seq}}}',
                ts=ts,
            )

        # Online causal detection + XAI + Risk-Adaptive Containment in C3
        if is_c3 and net_det is not None and proc_det is not None and risk_engine is not None:
            # Causal network window [t-4, t]
            win_events = [e for e in bus.events[max(0, prev_ev_idx - 300) :] if (ts - 5.0) <= e.ts <= (ts + 0.999999)]
            if len(bus.events) > 300:
                prev_ev_idx = len(bus.events)
            eff_win = float(min(tick, 5))
            w_ts = np.array([e.ts for e in win_events], dtype=float)
            ia_mean = float(np.mean(np.diff(w_ts))) if len(w_ts) > 1 else 5.0
            ia_std = float(np.std(np.diff(w_ts))) if len(w_ts) > 1 else 0.0
            cmd_cnt = sum(1 for e in win_events if "/command" in e.topic and e.action == "publish")
            auth_f = sum(1 for e in win_events if e.action == "auth_failure")
            acl_d = sum(1 for e in win_events if e.action in ("acl_denial", "network_blocked"))
            uniq_t = len({e.topic for e in win_events if e.topic})
            pay_m = float(np.mean([e.payload_bytes for e in win_events])) if win_events else 0.0

            x_net = np.array(
                [[len(win_events) / eff_win, cmd_cnt / eff_win, float(uniq_t), ia_mean, ia_std, float(auth_f), float(acl_d), pay_m]],
                dtype=float,
            )
            x_net_s = net_det.scaler.transform(x_net)
            net_score = float(net_det.model.decision_function(x_net_s)[0])
            net_parts: List[str] = []
            if auth_f > 0:
                net_parts.append(f"auth_failures={auth_f}")
            if acl_d > 0:
                net_parts.append(f"acl_or_net_denials={acl_d}")
            if net_score < net_det.threshold:
                net_parts.append(f"IsolationForest_score={net_score:.3f}<{net_det.threshold:.3f}")
            net_anom = len(net_parts) > 0
            net_reason = ";".join(net_parts)

            if net_anom and net_explainer is not None and (auth_f > 0 or acl_d > 0 or net_score < net_det.threshold - 0.05):
                exp_n = net_explainer.explain_sample(x_net_s[0], tick, "plant", "NETWORK", net_reason)
                c3_xai_logs.append({"scenario_id": scenario_id, "seed": seed, **exp_n.to_dict()})

            tick_anom = net_anom
            for rec in records:
                zid = rec.zone_id
                cfg = zone_configs[zid]
                obs_dt = rec.reported_temp_c - prev_temp[zid]
                exp_dt = _expected_delta_t(prev_temp[zid], rec.compressor_on, rec.defrost_on, cfg, ambient_base)
                prev_temp[zid] = rec.reported_temp_c
                phys_res = 0.0 if rec.door_open else abs(obs_dt - exp_dt)

                temp_hist[zid].append(rec.reported_temp_c)
                if len(temp_hist[zid]) > 10:
                    temp_hist[zid].pop(0)
                roll_std = float(np.std(temp_hist[zid])) if len(temp_hist[zid]) >= 5 else cfg.sensor_noise_std_c

                temp_err = rec.reported_temp_c - rec.setpoint_c
                state_inc = (rec.reported_temp_c > rec.setpoint_c + cfg.deadband_c + 0.5) and (not rec.compressor_on) and (not rec.defrost_on)

                x_proc = np.array(
                    [[temp_err, obs_dt, rec.power_kw, float(rec.compressor_on), float(rec.defrost_on), phys_res, roll_std]],
                    dtype=float,
                )
                x_proc_s = proc_det.scalers[zid].transform(x_proc)
                p_score = float(proc_det.models[zid].decision_function(x_proc_s)[0])

                p_parts: List[str] = []
                if state_inc:
                    p_parts.append("compressor_state_inconsistent")
                if roll_std < 0.005:
                    p_parts.append(f"frozen_sensor_std={roll_std:.4f}")
                if abs(temp_err) > 3.5:
                    p_parts.append(f"large_temp_error={temp_err:.2f}")
                if p_score < proc_det.thresholds[zid]:
                    p_parts.append(f"IsolationForest_score={p_score:.3f}<{proc_det.thresholds[zid]:.3f}")
                p_anom = len(p_parts) > 0
                p_reason = ";".join(p_parts)
                tick_anom = tick_anom or p_anom

                attr = "BOTH" if (net_anom and p_anom) else ("NETWORK" if net_anom else ("PROCESS" if p_anom else "NONE"))
                dec = risk_engine.evaluate_tick(
                    tick, zid, attr, net_reason, p_reason, temp_err,
                    reported_temp_c=rec.reported_temp_c, defrost_on=rec.defrost_on,
                )
                if attr != "NONE":
                    c3_risk_logs.append({"scenario_id": scenario_id, "seed": seed, **dec.to_dict()})
                if p_anom and proc_explainer is not None and zid in proc_explainer and dec.risk_tier in ("High", "Critical"):
                    exp_p = proc_explainer[zid].explain_sample(x_proc_s[0], tick, zid, "PROCESS", p_reason)
                    c3_xai_logs.append({"scenario_id": scenario_id, "seed": seed, **exp_p.to_dict()})
                if dec.containment_triggered and resp_ctrl is not None:
                    containment_ticks += 1
                    resp_ctrl.apply_containment(
                        tick, zid, dec.risk_score, dec.risk_tier,
                        scenario_id=scenario_id, seed=seed, triggering_reason=dec.triggering_reason,
                    )

            c3_pred_ticks[tick - 1] = tick_anom

    tel_df = pd.DataFrame(telemetry_rows)
    net_df = pd.DataFrame([{**e.to_dict(), "config_name": config_name, "scenario_id": scenario_id, "seed": seed} for e in bus.events])
    outcomes = injector.build_outcomes(config_name=config_name, scenario_id=scenario_id, seed=seed)
    resilience = compute_resilience_metrics(
        tel_df=tel_df,
        zone_configs=zone_configs,
        attacks=attacks,
        containment_ticks=containment_ticks,
        is_attack_scenario=len(attacks) > 0,
    )

    return {
        "tel_df": tel_df,
        "net_df": net_df,
        "outcomes": outcomes,
        "resilience": resilience,
        "c3_pred_ticks": c3_pred_ticks,
        "c3_risk_logs": c3_risk_logs,
        "c3_xai_logs": c3_xai_logs,
        "c3_response_logs": [l.to_dict() for l in resp_ctrl.logs] if resp_ctrl else [],
    }


def _bootstrap_ci(values: List[float], n_boot: int = 1000, seed: int = 42) -> Tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    mean_v = float(np.mean(arr))
    if len(arr) <= 1 or np.all(arr == arr[0]):
        return mean_v, mean_v, mean_v
    rng = np.random.default_rng(seed)
    boots = [float(np.mean(rng.choice(arr, size=len(arr), replace=True))) for _ in range(n_boot)]
    return mean_v, float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))


def run_phase8_evaluation(
    config_path: str = "configs/scenarios_v2.yaml",
    output_dir: str = "results/phase8_final",
) -> Dict[str, Any]:
    raw = load_simulation_config(config_path)
    sim_cfg = raw["simulation"]
    duration = int(sim_cfg["duration_seconds"])
    train_seed = int(sim_cfg["train_seed"])
    val_seed = int(sim_cfg["val_seed"])
    heldout_seeds = [int(s) for s in sim_cfg["heldout_seeds"]]
    scenario_ids = list(raw["scenarios"].keys())

    # 1. Train & Calibrate Benchmark Models (IF, OCSVM, LOF, PhysicsOnly) on train_seed=42, val_seed=101
    tr_run = run_v2_scenario("C2", "S0_normal", train_seed, config_path)
    val_run = run_v2_scenario("C2", "S0_normal", val_seed, config_path)

    net_models: Dict[str, BenchmarkNetworkDetector] = {}
    proc_models: Dict[str, BenchmarkProcessDetector] = {}
    for mname in ("IsolationForest", "OneClassSVM", "LocalOutlierFactor"):
        nd = BenchmarkNetworkDetector(model_name=mname, random_state=train_seed)
        nd.fit_and_calibrate(tr_run["net_df"], val_run["net_df"], duration_seconds=duration)
        net_models[mname] = nd

        pd_det = BenchmarkProcessDetector(model_name=mname, config_path=config_path, random_state=train_seed)
        pd_det.fit_and_calibrate(tr_run["tel_df"], val_run["tel_df"])
        proc_models[mname] = pd_det

    phys_only = BenchmarkProcessDetector(model_name="PhysicsOnly", config_path=config_path, random_state=train_seed)
    phys_only.fit_and_calibrate(tr_run["tel_df"], val_run["tel_df"])
    proc_models["PhysicsOnly"] = phys_only

    # 2. Calibrate Containment Persistence K and Edge-Dwell Threshold on validation seed=101
    val_fault_scenarios = ["S0_normal", "F1_compressor_degradation", "F2_sensor_malfunction", "F3_abnormal_defrost", "F4_load_change"]
    persistence_results: List[Dict[str, Any]] = []
    if_net = net_models["IsolationForest"]
    if_proc = proc_models["IsolationForest"]
    net_exp = AlertExplainer(NETWORK_FEATURE_COLS, if_net.model, "IsolationForest")
    proc_exps = {zid: AlertExplainer(PROCESS_FEATURE_COLS, if_proc.models[zid], "IsolationForest") for zid in if_proc.models}

    for k_cand in (2, 3):
        for d_cand in (10, 15, 20):
            spurious_containments = 0
            for sc_id in val_fault_scenarios:
                r_val = run_v2_scenario(
                    "C3", sc_id, val_seed, config_path, if_net, if_proc,
                    RiskAdaptiveEngine(persistence_k=k_cand, edge_dwell_threshold=d_cand), net_exp, proc_exps,
                )
                spurious_containments += len(r_val["c3_response_logs"])
            r_a8 = run_v2_scenario(
                "C3", "S7_compromised_maint_evasion", val_seed, config_path, if_net, if_proc,
                RiskAdaptiveEngine(persistence_k=k_cand, edge_dwell_threshold=d_cand), net_exp, proc_exps,
            )
            persistence_results.append({
                "persistence_k": k_cand,
                "edge_dwell_threshold": d_cand,
                "val_spurious_containments": spurious_containments,
                "val_a8_contained": len(r_a8["c3_response_logs"]) > 0,
                "val_a8_violation_s": r_a8["resilience"]["safety_violation_duration_s"],
            })

    # Choose (k, d) prioritizing A8 containment and minimal spurious fault containments, preferring higher k/d on ties
    best_cal = sorted(
        persistence_results,
        key=lambda r: (r["val_spurious_containments"], not r["val_a8_contained"], -r["persistence_k"], -r["edge_dwell_threshold"]),
    )[0]
    chosen_k = int(best_cal["persistence_k"])
    chosen_d_edge = int(best_cal["edge_dwell_threshold"])
    frozen_risk_engine = RiskAdaptiveEngine(persistence_k=chosen_k, edge_dwell_threshold=chosen_d_edge)

    # 3. Held-Out 5-Seed Evaluation (C0, C1, C2, C3)
    proc_os = psutil.Process(os.getpid())
    seed_cfg_rows: List[Dict[str, Any]] = []
    resilience_rows: List[Dict[str, Any]] = []
    gt_rows: List[Dict[str, Any]] = []
    risk_logs_all: List[Dict[str, Any]] = []
    xai_logs_all: List[Dict[str, Any]] = []
    resp_logs_all: List[Dict[str, Any]] = []
    sample_tel: List[pd.DataFrame] = []
    sample_net: List[pd.DataFrame] = []

    # Also track model benchmarking + ablation on first 2 heldout seeds or all 5 seeds
    bench_rows: List[Dict[str, Any]] = []
    ablation_rows: List[Dict[str, Any]] = []

    # Cache C2 raw simulation traces for separate benchmarking & ablation timing (F-05)
    c2_cached_runs: List[Tuple[int, str, pd.DataFrame, pd.DataFrame, np.ndarray, List[Any]]] = []

    for cfg_name in ("C0", "C1", "C2", "C3"):
        print(f"[Phase 8] Evaluating configuration {cfg_name} across 5 seeds...", flush=True)
        for seed in heldout_seeds:
            t_wall0 = time.perf_counter()
            cpu0 = proc_os.cpu_times()
            peak_rss = proc_os.memory_info().rss

            tp = fp = tn = fn = 0
            ev_total = ev_det = 0
            latencies: List[float] = []
            atk_succ = 0
            viol_sum = 0
            max_dev_max = 0.0
            rec_times: List[float] = []
            avails: List[float] = []
            y_true_all: List[int] = []
            y_score_all: List[float] = []

            for sc_id in scenario_ids:
                attacks = list(raw["scenarios"][sc_id].get("attacks", []))
                gt_ticks = np.zeros(duration, dtype=bool)
                for a in attacks:
                    gt_ticks[max(0, int(a["start_tick"]) - 1) : min(duration, int(a["end_tick"]))] = True

                run_out = run_v2_scenario(
                    config_name=cfg_name,
                    scenario_id=sc_id,
                    seed=seed,
                    config_path=config_path,
                    net_det=if_net if cfg_name == "C3" else None,
                    proc_det=if_proc if cfg_name == "C3" else None,
                    risk_engine=frozen_risk_engine if cfg_name == "C3" else None,
                    net_explainer=net_exp if cfg_name == "C3" else None,
                    proc_explainer=proc_exps if cfg_name == "C3" else None,
                )
                peak_rss = max(peak_rss, proc_os.memory_info().rss)

                if seed == heldout_seeds[0]:
                    sample_tel.append(run_out["tel_df"])
                    sample_net.append(run_out["net_df"])

                risk_logs_all.extend(run_out["c3_risk_logs"])
                xai_logs_all.extend(run_out["c3_xai_logs"])
                resp_logs_all.extend(run_out["c3_response_logs"])

                res = run_out["resilience"]
                resilience_rows.append({"config_name": cfg_name, "scenario_id": sc_id, "seed": seed, **res})
                viol_sum += int(res["safety_violation_duration_s"])
                max_dev_max = max(max_dev_max, float(res["max_temp_deviation_c"]))
                if attacks:
                    rec_times.append(float(res["recovery_time_s"]))
                else:
                    avails.append(float(res["equipment_availability"]))

                for o in run_out["outcomes"]:
                    od = o.to_dict()
                    gt_rows.append(od)
                    ev_total += 1
                    if od["successful"]:
                        atk_succ += 1

                if cfg_name in ("C2", "C3"):
                    if cfg_name == "C2":
                        nf = if_net.detect(run_out["net_df"], duration)
                        pf = if_proc.detect(run_out["tel_df"])
                        fused_df, _ = correlate_alerts(nf, pf, merge_gap_ticks=5)
                        pred_ticks = fused_df["fused_anomaly"].to_numpy(dtype=bool)
                        p_min_score = pf.groupby("tick")["proc_score"].min().reindex(range(1, duration + 1), fill_value=0.0).to_numpy()
                        n_score = nf["net_score"].to_numpy()
                        comb_score = -np.minimum(n_score, p_min_score)
                        y_true_all.extend(gt_ticks.astype(int).tolist())
                        y_score_all.extend(comb_score.tolist())
                        c2_cached_runs.append((seed, sc_id, run_out["net_df"], run_out["tel_df"], gt_ticks, run_out["outcomes"]))
                    else:
                        pred_ticks = run_out["c3_pred_ticks"]

                    tp += int(np.sum(pred_ticks & gt_ticks))
                    fp += int(np.sum(pred_ticks & ~gt_ticks))
                    tn += int(np.sum(~pred_ticks & ~gt_ticks))
                    fn += int(np.sum(~pred_ticks & gt_ticks))

                    for o in run_out["outcomes"]:
                        w = pred_ticks[o.start_tick - 1 : o.end_tick]
                        if np.any(w):
                            ev_det += 1
                            latencies.append(float(np.argmax(w)))

            wall_s = time.perf_counter() - t_wall0
            cpu1 = proc_os.cpu_times()
            cpu_s = (cpu1.user - cpu0.user) + (cpu1.system - cpu0.system)

            has_det = cfg_name in ("C2", "C3")
            prec = (tp / (tp + fp)) if (has_det and (tp + fp) > 0) else None
            rec = (tp / (tp + fn)) if (has_det and (tp + fn) > 0) else None
            f1 = (2 * prec * rec / (prec + rec)) if (prec is not None and rec is not None and (prec + rec) > 0) else None
            fpr = (fp / (fp + tn)) if (has_det and (fp + tn) > 0) else None
            fnr = (fn / (tp + fn)) if (has_det and (tp + fn) > 0) else None
            roc_auc = float(roc_auc_score(y_true_all, y_score_all)) if (cfg_name == "C2" and len(set(y_true_all)) > 1) else None
            pr_auc = float(average_precision_score(y_true_all, y_score_all)) if (cfg_name == "C2" and len(set(y_true_all)) > 1) else None

            seed_cfg_rows.append({
                "config_name": cfg_name,
                "seed": seed,
                "attack_success_rate": round(atk_succ / ev_total, 4),
                "events_total": ev_total,
                "events_detected": ev_det if has_det else None,
                "event_detection_rate": round(ev_det / ev_total, 4) if has_det else None,
                "mean_latency_s": round(float(np.mean(latencies)), 3) if (has_det and latencies) else None,
                "tick_precision": round(prec, 4) if prec is not None else None,
                "tick_recall": round(rec, 4) if rec is not None else None,
                "tick_f1": round(f1, 4) if f1 is not None else None,
                "tick_fpr": round(fpr, 4) if fpr is not None else None,
                "tick_fnr": round(fnr, 4) if fnr is not None else None,
                "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
                "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
                "safety_violation_duration_s": viol_sum,
                "max_temp_deviation_c": round(max_dev_max, 4),
                "mean_recovery_time_s": round(float(np.mean(rec_times)), 2) if rec_times else 0.0,
                "equipment_availability": round(float(np.mean(avails)), 4) if avails else 1.0,
                "cpu_time_s": round(cpu_s, 4),
                "wall_time_s": round(wall_s, 4),
                "peak_rss_mb": round(peak_rss / (1024 * 1024), 2),
            })

    seed_df = pd.DataFrame(seed_cfg_rows)
    res_df = pd.DataFrame(resilience_rows)

    # 3b. Separate Detector Benchmarking & Ablation Runtimes (F-05)
    bench_runtimes: List[Dict[str, Any]] = []
    for bname in ("IsolationForest", "OneClassSVM", "LocalOutlierFactor"):
        bt0 = proc_os.cpu_times()
        bw0 = time.perf_counter()
        for seed, sc_id, net_d, tel_d, gt_t, _ in c2_cached_runs:
            bnf = net_models[bname].detect(net_d, duration)
            bpf = proc_models[bname].detect(tel_d)
            bfused, _ = correlate_alerts(bnf, bpf, merge_gap_ticks=5)
            bp = bfused["fused_anomaly"].to_numpy(dtype=bool)
            bench_rows.append({
                "model": bname, "seed": seed, "scenario_id": sc_id,
                "tp": int(np.sum(bp & gt_t)), "fp": int(np.sum(bp & ~gt_t)),
                "tn": int(np.sum(~bp & ~gt_t)), "fn": int(np.sum(~bp & gt_t)),
            })
        bt1 = proc_os.cpu_times()
        bench_runtimes.append({
            "workload": f"Benchmark_{bname}",
            "total_cpu_s": round((bt1.user - bt0.user) + (bt1.system - bt0.system), 4),
            "wall_time_s": round(time.perf_counter() - bw0, 4),
            "runs": len(c2_cached_runs),
        })

    bt0 = proc_os.cpu_times()
    bw0 = time.perf_counter()
    for seed, sc_id, _, tel_d, gt_t, _ in c2_cached_runs:
        bpf_p = phys_only.detect(tel_d)
        bp_p = bpf_p.groupby("tick")["proc_anomaly"].any().reindex(range(1, duration + 1), fill_value=False).to_numpy(dtype=bool)
        bench_rows.append({
            "model": "PhysicsOnly", "seed": seed, "scenario_id": sc_id,
            "tp": int(np.sum(bp_p & gt_t)), "fp": int(np.sum(bp_p & ~gt_t)),
            "tn": int(np.sum(~bp_p & ~gt_t)), "fn": int(np.sum(~bp_p & gt_t)),
        })
    bt1 = proc_os.cpu_times()
    bench_runtimes.append({
        "workload": "Benchmark_PhysicsOnly",
        "total_cpu_s": round((bt1.user - bt0.user) + (bt1.system - bt0.system), 4),
        "wall_time_s": round(time.perf_counter() - bw0, 4),
        "runs": len(c2_cached_runs),
    })

    at0 = proc_os.cpu_times()
    aw0 = time.perf_counter()
    for seed, sc_id, net_d, tel_d, gt_t, outcomes_list in c2_cached_runs:
        nf = if_net.detect(net_d, duration)
        pf = if_proc.detect(tel_d)
        fused_df, _ = correlate_alerts(nf, pf, merge_gap_ticks=5)
        net_only = nf["net_anomaly"].to_numpy(dtype=bool)
        proc_only = pf.groupby("tick")["proc_anomaly"].any().reindex(range(1, duration + 1), fill_value=False).to_numpy(dtype=bool)
        hyb = fused_df["fused_anomaly"].to_numpy(dtype=bool)
        for mode_name, m_pred in (("NetworkOnly", net_only), ("ProcessOnly", proc_only), ("Hybrid", hyb)):
            for o in outcomes_list:
                w = m_pred[o.start_tick - 1 : o.end_tick]
                ablation_rows.append({
                    "seed": seed, "scenario_id": sc_id, "attack_id": o.attack_id,
                    "mode": mode_name, "detected": int(np.any(w)),
                    "tp": int(np.sum(m_pred & gt_t)), "fp": int(np.sum(m_pred & ~gt_t)),
                })
    at1 = proc_os.cpu_times()
    bench_runtimes.append({
        "workload": "Ablation_Net_Proc_Hybrid",
        "total_cpu_s": round((at1.user - at0.user) + (at1.system - at0.system), 4),
        "wall_time_s": round(time.perf_counter() - aw0, 4),
        "runs": len(c2_cached_runs),
    })

    # 4. Statistical Summaries (95% Bootstrap CIs + Paired Wilcoxon Tests)
    ci_rows: List[Dict[str, Any]] = []
    for cfg_name, cdf in seed_df.groupby("config_name"):
        for col in ("attack_success_rate", "safety_violation_duration_s", "max_temp_deviation_c", "equipment_availability", "tick_f1", "tick_fpr", "event_detection_rate"):
            vals = cdf[col].dropna().tolist()
            if vals:
                m, lo, hi = _bootstrap_ci(vals)
                ci_rows.append({"config_name": cfg_name, "metric": col, "mean": round(m, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4)})
    ci_df = pd.DataFrame(ci_rows)

    stat_rows: List[Dict[str, Any]] = []
    for c_a, c_b, metric_name, hyp in (
        ("C0", "C1", "safety_violation_duration_s", "H1"),
        ("C2", "C3", "safety_violation_duration_s", "H4"),
        ("C2", "C3", "max_temp_deviation_c", "H4"),
    ):
        a_vals = res_df[res_df["config_name"] == c_a].sort_values(["seed", "scenario_id"])[metric_name].to_numpy(dtype=float)
        b_vals = res_df[res_df["config_name"] == c_b].sort_values(["seed", "scenario_id"])[metric_name].to_numpy(dtype=float)
        diff = a_vals - b_vals
        n_zero = int(np.sum(diff == 0))
        n_eff = int(np.sum(diff != 0))
        if n_eff > 0:
            stat_v, p_val = stats.wilcoxon(a_vals, b_vals)
            d_eff = float(np.mean(diff) / (np.std(diff, ddof=1) + 1e-9))
        else:
            stat_v, p_val, d_eff = 0.0, 1.0, 0.0
        stat_rows.append({
            "hypothesis": hyp, "comparison": f"{c_a}_vs_{c_b}", "metric": metric_name,
            "n_pairs": len(a_vals), "n_zero_difference": n_zero, "n_eff": n_eff,
            "mean_diff": round(float(np.mean(diff)), 4),
            "wilcoxon_stat": float(stat_v), "p_value": round(float(p_val), 6), "cohens_d": round(d_eff, 4),
        })
    stat_df = pd.DataFrame(stat_rows)

    # 5. Risk-Weight Sensitivity Analysis on validation seed=101 S2b
    sens_rows: List[Dict[str, Any]] = []
    for label, w in (
        ("Default (0.30,0.30,0.20,0.20)", RiskWeights(0.30, 0.30, 0.20, 0.20)),
        ("Likelihood+0.10", RiskWeights(0.40, 0.25, 0.15, 0.20)),
        ("Impact+0.10", RiskWeights(0.25, 0.40, 0.15, 0.20)),
        ("Criticality+0.10", RiskWeights(0.25, 0.25, 0.20, 0.30)),
    ):
        r_s = run_v2_scenario(
            "C3", "S2b_compromised_cred_tamper", val_seed, config_path, if_net, if_proc,
            RiskAdaptiveEngine(weights=w, persistence_k=chosen_k, edge_dwell_threshold=chosen_d_edge), net_exp, proc_exps,
        )
        sens_rows.append({
            "weight_profile": label,
            "containment_triggered": len(r_s["c3_response_logs"]) > 0,
            "first_containment_tick": r_s["c3_response_logs"][0]["tick"] if r_s["c3_response_logs"] else None,
            "violation_s": r_s["resilience"]["safety_violation_duration_s"],
        })
    sens_df = pd.DataFrame(sens_rows)

    # 6. Export all Phase 8 artifacts
    out = Path(output_dir)
    plots_dir = out / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    pd.concat(sample_tel, ignore_index=True).to_csv(out / "telemetry_sample.csv", index=False)
    pd.concat(sample_net, ignore_index=True).to_csv(out / "network_events_sample.csv", index=False)
    pd.DataFrame(gt_rows).to_csv(out / "ground_truth.csv", index=False)
    seed_df.to_csv(out / "config_comparison_5seed.csv", index=False)
    res_df.to_csv(out / "resilience_by_scenario.csv", index=False)
    ci_df.to_csv(out / "confidence_intervals.csv", index=False)
    stat_df.to_csv(out / "statistical_tests.csv", index=False)
    sens_df.to_csv(out / "sensitivity_analysis.csv", index=False)
    pd.DataFrame(risk_logs_all).to_csv(out / "risk_decisions.csv", index=False)
    pd.DataFrame(xai_logs_all).to_csv(out / "explanation_evidence.csv", index=False)
    resp_cols = ["scenario_id", "seed", "zone_id", "tick", "risk_decision_tick", "risk_score", "risk_level", "action_taken", "triggering_reason", "details"]
    pd.DataFrame(resp_logs_all, columns=resp_cols).to_csv(out / "response_logs.csv", index=False)

    # F-01 & F-05: Explicit runtime summary with total_cpu_s, mean_seed_cpu_s, total_evaluated_ticks, per_tick_cpu_ms
    total_eval_ticks = len(heldout_seeds) * len(scenario_ids) * duration
    rt_rows: List[Dict[str, Any]] = []
    for cfg_name in ("C0", "C1", "C2", "C3"):
        c_sub = seed_df[seed_df["config_name"] == cfg_name]
        tot_cpu = float(c_sub["cpu_time_s"].sum())
        mean_cpu = float(c_sub["cpu_time_s"].mean())
        rt_rows.append({
            "workload": f"Config_{cfg_name}",
            "total_cpu_s": round(tot_cpu, 4),
            "mean_seed_cpu_s": round(mean_cpu, 4),
            "total_evaluated_ticks": total_eval_ticks,
            "per_tick_cpu_ms": round(tot_cpu / total_eval_ticks * 1000.0, 4),
            "mean_peak_rss_mb": round(float(c_sub["peak_rss_mb"].mean()), 2),
        })
    runtime_df = pd.DataFrame(rt_rows)
    runtime_df.to_csv(out / "runtime_summary.csv", index=False)
    pd.DataFrame(bench_runtimes).to_csv(out / "benchmark_runtimes.csv", index=False)

    bench_df = pd.DataFrame(bench_rows)
    bench_sum = bench_df.groupby("model")[["tp", "fp", "tn", "fn"]].sum().reset_index()
    bench_sum["precision"] = (bench_sum["tp"] / (bench_sum["tp"] + bench_sum["fp"]).replace(0, 1)).round(4)
    bench_sum["recall"] = (bench_sum["tp"] / (bench_sum["tp"] + bench_sum["fn"]).replace(0, 1)).round(4)
    bench_sum["f1"] = (2 * bench_sum["precision"] * bench_sum["recall"] / (bench_sum["precision"] + bench_sum["recall"]).replace(0, 1)).round(4)
    bench_sum["fpr"] = (bench_sum["fp"] / (bench_sum["fp"] + bench_sum["tn"]).replace(0, 1)).round(4)
    bench_sum.to_csv(out / "benchmark_models.csv", index=False)

    abl_df = pd.DataFrame(ablation_rows)
    abl_sum = abl_df.groupby("mode").agg(events_detected=("detected", "sum"), total_events=("detected", "count"), tp=("tp", "sum"), fp=("fp", "sum")).reset_index()
    abl_sum["event_recall"] = (abl_sum["events_detected"] / abl_sum["total_events"]).round(4)
    abl_sum.to_csv(out / "ablation_results.csv", index=False)

    # Plots
    agg = seed_df.groupby("config_name")[["attack_success_rate", "safety_violation_duration_s", "max_temp_deviation_c", "cpu_time_s"]].mean().reindex(["C0", "C1", "C2", "C3"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 4), dpi=150)
    ax1.bar(agg.index, agg["attack_success_rate"], color=["#6c757d", "#0d6efd", "#198754", "#6f42c1"])
    ax1.set_title("Mean Attack Success Rate (5 Seeds)")
    ax1.set_ylim(0, 1.0)
    ax1.grid(axis="y", alpha=0.3)
    ax2.bar(agg.index, agg["safety_violation_duration_s"], color=["#6c757d", "#0d6efd", "#198754", "#6f42c1"])
    ax2.set_title("Mean Safety Violation Duration (s)")
    ax2.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(plots_dir / "c0_to_c3_resilience.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4), dpi=150)
    x = np.arange(len(bench_sum))
    ax.bar(x - 0.15, bench_sum["f1"], 0.3, label="F1-Score")
    ax.bar(x + 0.15, bench_sum["fpr"], 0.3, label="FPR")
    ax.set_xticks(x)
    ax.set_xticklabels(bench_sum["model"])
    ax.set_title("Detector Benchmarking Across 5 Held-Out Seeds")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(plots_dir / "detector_benchmark.png")
    plt.close(fig)

    summary = {
        "protocol": {"train_seed": train_seed, "val_seed": val_seed, "heldout_seeds": heldout_seeds},
        "persistence_calibration": persistence_results,
        "frozen_persistence_k": chosen_k,
        "frozen_edge_dwell_threshold": chosen_d_edge,
        "total_evaluated_ticks_per_config": total_eval_ticks,
        "runtime_summary": rt_rows,
        "benchmark_runtimes": bench_runtimes,
        "xai_total_latency_s": round(sum(float(x["latency_ms"]) for x in xai_logs_all) / 1000.0, 4),
        "mean_by_config": agg.reset_index().to_dict(orient="records"),
    }
    (out / "phase8_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 8 5-seed experimental evaluation.")
    parser.add_argument("--config", type=str, default="configs/scenarios_v2.yaml")
    parser.add_argument("--output-dir", type=str, default="results/phase8_final")
    args = parser.parse_args()
    summary = run_phase8_evaluation(config_path=args.config, output_dir=args.output_dir)
    print("Phase 8 remediation complete. Frozen k:", summary["frozen_persistence_k"], "Frozen edge_dwell:", summary["frozen_edge_dwell_threshold"])
    print(pd.DataFrame(summary["runtime_summary"]).to_string(index=False))
    print(pd.DataFrame(summary["mean_by_config"]).to_string(index=False))


if __name__ == "__main__":
    main()
