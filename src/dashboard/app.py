"""Streamlit Security Monitoring Dashboard for Simulated Supermarket Refrigeration."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.experiments.reporting import (
    build_audited_comparison,
    load_csv_safe,
    load_json_safe,
)

st.set_page_config(
    page_title="Supermarket Refrigeration Cybersecurity Monitor",
    layout="wide",
)

st.title("Supermarket Refrigeration Cybersecurity Monitoring Dashboard")
st.caption(
    "Controlled Software-Based Research Simulation (Non-Production) — "
    "Baseline vs. Configuration A vs. Configuration B"
)

PHASE3_DIR = Path("results/phase3")
PHASE4_DIR = Path("results/phase4")

# Load experimental datasets safely
tel_df, tel_err = load_csv_safe(PHASE3_DIR / "telemetry.csv")
net_df, net_err = load_csv_safe(PHASE3_DIR / "network_events.csv")
gt_df, gt_err = load_csv_safe(PHASE3_DIR / "ground_truth.csv")
alerts_df, alerts_err = load_csv_safe(PHASE4_DIR / "phase4_alerts.csv")
inc_df, inc_err = load_csv_safe(PHASE4_DIR / "phase4_incidents.csv")
summary_json, sum_err = load_json_safe(PHASE4_DIR / "phase4_summary.json")
audited_df, atk_df, fp_breakdown, audit_errs = build_audited_comparison(PHASE4_DIR)

for err in [tel_err, net_err, gt_err, alerts_err, inc_err, sum_err, *audit_errs]:
    if err:
        st.warning(err)

# Sidebar controls
st.sidebar.header("Simulation Filter")
configs = ["Baseline", "Config_A", "Config_B"]
selected_config = st.sidebar.selectbox("Configuration", configs, index=2)

scenarios = (
    sorted(tel_df["scenario_id"].unique().tolist())
    if tel_df is not None and "scenario_id" in tel_df.columns
    else ["S0_normal"]
)
selected_scenario = st.sidebar.selectbox("Scenario", scenarios, index=0)

seeds = (
    sorted(tel_df["seed"].unique().tolist())
    if tel_df is not None and "seed" in tel_df.columns
    else [202]
)
default_seed_idx = seeds.index(202) if 202 in seeds else 0
selected_seed = st.sidebar.selectbox("Seed", seeds, index=default_seed_idx)

tabs = st.tabs(
    [
        "1. Executive Overview",
        "2. Live / Replay Monitoring",
        "3. Network Security",
        "4. Process Security",
        "5. Incident Management",
        "6. Experimental Comparison",
        "7. Data Export",
        "8. Phase 8 (C3 XAI & Risk-Adaptive)",
    ]
)

# Filter telemetry for selected slice
if tel_df is not None:
    tel_slice = tel_df[
        (tel_df["config_name"] == selected_config)
        & (tel_df["scenario_id"] == selected_scenario)
        & (tel_df["seed"] == selected_seed)
    ].copy()
else:
    tel_slice = pd.DataFrame()

# ------------------------------------------------------------------
# 1. Executive Overview
# ------------------------------------------------------------------
with tabs[0]:
    st.subheader(f"Executive Overview — {selected_config} | {selected_scenario} (Seed {selected_seed})")
    if tel_slice.empty:
        st.info("No telemetry records available for this selection.")
    else:
        latest_tick = int(tel_slice["tick"].max())
        latest = tel_slice[tel_slice["tick"] == latest_tick].set_index("zone_id")

        cols = st.columns(3)
        for idx, zid in enumerate(["chilled_dairy", "frozen_meat", "fresh_produce"]):
            with cols[idx]:
                if zid in latest.index:
                    r = latest.loc[zid]
                    st.metric(
                        label=zid.replace("_", " ").title(),
                        value=f"{r['reported_temp_c']:.2f} °C",
                        delta=f"Setpoint {r['setpoint_c']:.1f} °C",
                    )
                    st.write(
                        f"Compressor: **{'ON' if r['compressor_on'] else 'OFF'}** | "
                        f"Defrost: **{'ON' if r['defrost_on'] else 'OFF'}** | "
                        f"Safe: **{'YES' if r['in_safe_range'] else 'BREACH'}**"
                    )

        st.divider()
        sec_status = "Detection Active (Network + Process)" if selected_config == "Config_B" else (
            "Preventive Only (Auth/ACL/Gateway)" if selected_config == "Config_A" else "Unprotected Baseline"
        )
        st.info(f"**Security Posture:** {sec_status}")

# ------------------------------------------------------------------
# 2. Live / Replay Monitoring
# ------------------------------------------------------------------
with tabs[1]:
    st.subheader("Telemetry Replay: Reported vs. Physical Ground Truth")
    if tel_slice.empty:
        st.info("No telemetry data to replay.")
    else:
        max_tick = int(tel_slice["tick"].max())
        tick_range = st.slider("Replay Tick Window", 1, max_tick, (1, max_tick))
        view = tel_slice[tel_slice["tick"].between(tick_range[0], tick_range[1])]

        for zid in ["chilled_dairy", "frozen_meat", "fresh_produce"]:
            zview = view[view["zone_id"] == zid].set_index("tick")
            if not zview.empty:
                st.markdown(f"**Zone: `{zid}`**")
                st.line_chart(zview[["reported_temp_c", "physical_temp_c", "setpoint_c"]])

        st.dataframe(
            view.groupby("zone_id")[["reported_temp_c", "physical_temp_c", "in_safe_range", "is_spoofed"]]
            .agg({"reported_temp_c": ["min", "max"], "physical_temp_c": ["min", "max"], "in_safe_range": "all", "is_spoofed": "any"}),
            use_container_width=True,
        )

# ------------------------------------------------------------------
# 3. Network Security
# ------------------------------------------------------------------
with tabs[2]:
    st.subheader("Network Security & MQTT Traffic Events")
    if net_df is None:
        st.info("No network event log available.")
    else:
        net_slice = net_df[
            (net_df["config_name"] == selected_config)
            & (net_df["scenario_id"] == selected_scenario)
            & (net_df["seed"] == selected_seed)
        ].copy()
        if net_slice.empty:
            st.info("No network events for this selection.")
        else:
            auth_fails = int((net_slice["action"] == "auth_failure").sum())
            acl_denies = int(net_slice["action"].isin(["acl_denial", "network_blocked"]).sum())
            pubs = int((net_slice["action"] == "publish").sum())

            c1, c2, c3 = st.columns(3)
            c1.metric("Allowed Publishes", pubs)
            c2.metric("Auth Failures", auth_fails)
            c3.metric("ACL / Network Blocks", acl_denies)

            net_slice["tick_bin"] = net_slice["ts"].astype(int).clip(lower=1)
            rate_df = net_slice.groupby("tick_bin").size().rename("events_per_sec")
            st.line_chart(rate_df)

            denied = net_slice[~net_slice["allowed"]]
            if not denied.empty:
                st.markdown("**Blocked / Denied Network Events (Sample)**")
                st.dataframe(denied.head(50), use_container_width=True)

# ------------------------------------------------------------------
# 4. Process Security
# ------------------------------------------------------------------
with tabs[3]:
    st.subheader("Process Security & Sensor Spoofing Indicators")
    if tel_slice.empty:
        st.info("No process telemetry available.")
    else:
        proc_view = tel_slice.copy()
        proc_view["temp_deviation_c"] = proc_view["reported_temp_c"] - proc_view["setpoint_c"]
        proc_view["spoof_discrepancy_c"] = (proc_view["physical_temp_c"] - proc_view["reported_temp_c"]).abs()

        spoof_count = int(proc_view["is_spoofed"].sum())
        breach_count = int((~proc_view["in_safe_range"]).sum())
        c1, c2 = st.columns(2)
        c1.metric("Spoofed Telemetry Ticks", spoof_count)
        c2.metric("Physical Safe-Range Breach Ticks", breach_count)

        frozen = proc_view[proc_view["zone_id"] == "frozen_meat"].set_index("tick")
        if not frozen.empty:
            st.markdown("**Frozen Meat: Setpoint Deviation & Spoofing Discrepancy (°C)**")
            st.line_chart(frozen[["temp_deviation_c", "spoof_discrepancy_c"]])

# ------------------------------------------------------------------
# 5. Incident Management
# ------------------------------------------------------------------
with tabs[4]:
    st.subheader("Correlated Security Incidents (Phase 4 Fusion)")
    if inc_df is None or inc_df.empty:
        st.info("No incident records available.")
    else:
        inc_slice = inc_df[
            (inc_df["config_name"] == selected_config) & (inc_df["scenario_id"] == selected_scenario)
        ]
        if inc_slice.empty:
            st.info("No correlated incidents for this configuration/scenario (expected when detectors are disabled).")
        else:
            st.dataframe(inc_slice, use_container_width=True)

        if atk_df is not None and not atk_df.empty:
            st.markdown("**Attack-Wise Detection & Latency (Held-out Seed 202)**")
            st.dataframe(atk_df[atk_df["config_name"] == selected_config], use_container_width=True)

# ------------------------------------------------------------------
# 6. Experimental Comparison
# ------------------------------------------------------------------
with tabs[5]:
    st.subheader("Audited Configuration Comparison (Held-out Seed 202)")
    if audited_df.empty:
        st.info("Phase 4 evaluation summary not found.")
    else:
        display_df = audited_df.copy().fillna("N/A (No Detector)")
        st.dataframe(display_df, use_container_width=True)

        if fp_breakdown:
            st.markdown(
                "**Config_B False-Positive Breakdown (224 FP ticks / 2,824 negative ticks = 7.93%):** "
                + ", ".join(f"`{k}`: {v}" for k, v in sorted(fp_breakdown.items()))
                + ". Elevated FPs in `S2b` and `S3` occur during post-attack thermal recovery transients."
            )

        plot_dir = PHASE4_DIR / "plots"
        plot_files = [
            ("Precision / Recall / F1 / ASR", plot_dir / "precision_recall_f1.png"),
            ("FPR & Detection Latency", plot_dir / "fpr_latency_comparison.png"),
            ("Attack-Wise Detection (Config_B)", plot_dir / "attack_wise_detection.png"),
            ("CPU & Memory Overhead", plot_dir / "overhead_comparison.png"),
            ("Confusion Matrices", plot_dir / "confusion_matrices.png"),
        ]
        for title, ppath in plot_files:
            if ppath.exists():
                st.image(str(ppath), caption=title)

# ------------------------------------------------------------------
# 7. Data Export
# ------------------------------------------------------------------
with tabs[6]:
    st.subheader("Reproducible Data & Summary Export")
    if summary_json is not None:
        st.json(summary_json.get("split_protocol", {}))
        st.download_button(
            "Download Phase 4 Summary (JSON)",
            data=json.dumps(summary_json, indent=2),
            file_name="phase4_summary.json",
            mime="application/json",
        )
    if not audited_df.empty:
        st.download_button(
            "Download Audited Comparison (CSV)",
            data=audited_df.to_csv(index=False),
            file_name="audited_config_comparison.csv",
            mime="text/csv",
        )
    if atk_df is not None and not atk_df.empty:
        st.download_button(
            "Download Attack-Wise Results (CSV)",
            data=atk_df.to_csv(index=False),
            file_name="phase4_attack_wise_results.csv",
            mime="text/csv",
        )

# ------------------------------------------------------------------
# 8. Phase 8 (C3 XAI, Risk-Adaptive & Resilience)
# ------------------------------------------------------------------
with tabs[7]:
    st.subheader("Phase 8 — Explainable & Risk-Adaptive Framework (C0–C3, 5 Held-Out Seeds)")
    p8_dir = Path("results/phase8")
    p8_cmp, p8_err1 = load_csv_safe(p8_dir / "config_comparison_5seed.csv")
    p8_ci, _ = load_csv_safe(p8_dir / "confidence_intervals.csv")
    p8_stat, _ = load_csv_safe(p8_dir / "statistical_tests.csv")
    p8_bench, _ = load_csv_safe(p8_dir / "benchmark_models.csv")
    p8_xai, _ = load_csv_safe(p8_dir / "explanation_evidence.csv")
    p8_risk, _ = load_csv_safe(p8_dir / "risk_decisions.csv")
    p8_resp, _ = load_csv_safe(p8_dir / "response_logs.csv")

    if p8_err1 or p8_cmp is None:
        st.info("Phase 8 results not generated yet. Run `python -m src.experiments.evaluate_phase8`.")
    else:
        st.markdown("**5-Seed Mean Performance (C0–C3)**")
        st.dataframe(
            p8_cmp.groupby("config_name").mean(numeric_only=True).reindex(["C0", "C1", "C2", "C3"]).fillna("N/A"),
            use_container_width=True,
        )
        if p8_ci is not None and not p8_ci.empty:
            st.markdown("**95% Bootstrap Confidence Intervals**")
            st.dataframe(p8_ci, use_container_width=True)
        if p8_stat is not None and not p8_stat.empty:
            st.markdown("**Paired Wilcoxon Statistical Tests**")
            st.dataframe(p8_stat, use_container_width=True)
        if p8_bench is not None and not p8_bench.empty:
            st.markdown("**Detector Benchmarking (IF vs. OCSVM vs. LOF vs. PhysicsOnly)**")
            st.dataframe(p8_bench, use_container_width=True)
        if p8_resp is not None and not p8_resp.empty:
            st.markdown("**C3 Simulated Containment Actions (Sample)**")
            st.dataframe(p8_resp.head(30), use_container_width=True)
        if p8_xai is not None and not p8_xai.empty:
            st.markdown("**XAI Feature Attribution Evidence (Sample)**")
            st.dataframe(p8_xai.head(30), use_container_width=True)
        if p8_risk is not None and not p8_risk.empty:
            st.markdown("**Risk Decisions (Sample)**")
            st.dataframe(p8_risk.head(30), use_container_width=True)
        for pname, cap in (
            (p8_dir / "plots" / "c0_to_c3_resilience.png", "C0–C3 ASR & Safety Violation Duration"),
            (p8_dir / "plots" / "detector_benchmark.png", "Detector Benchmarking (5 Seeds)"),
        ):
            if pname.exists():
                st.image(str(pname), caption=cap)
