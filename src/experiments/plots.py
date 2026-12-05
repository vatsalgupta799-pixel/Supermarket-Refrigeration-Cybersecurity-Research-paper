"""Publication-ready Matplotlib visualizations for Phase 4 experimental results."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def generate_phase4_plots(
    config_df: pd.DataFrame,
    attack_df: pd.DataFrame,
    cm_df: pd.DataFrame,
    output_dir: Path | str = "results/phase4/plots",
) -> None:
    """Generate all Phase 4 comparison and confusion-matrix PNG charts."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "figure.dpi": 150})

    # 1. Precision / Recall / F1 / ASR Comparison
    fig, ax = plt.subplots(figsize=(8, 4.5))
    metrics = ["precision", "recall", "f1_score", "attack_success_rate"]
    labels = ["Precision", "Recall", "F1-Score", "Attack Success Rate"]
    x = np.arange(len(config_df))
    width = 0.18
    for i, (m, lbl) in enumerate(zip(metrics, labels)):
        ax.bar(x + (i - 1.5) * width, config_df[m], width, label=lbl)
    ax.set_xticks(x)
    ax.set_xticklabels(config_df["config_name"])
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Rate (0.0 – 1.0)")
    ax.set_title("Security & Detection Performance Across Configurations (Held-out Seed 202)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "precision_recall_f1.png")
    plt.close(fig)

    # 2. False-Positive Rate & Mean Detection Latency
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4))
    ax1.bar(config_df["config_name"], config_df["fpr"] * 100.0, color=["#6c757d", "#0d6efd", "#198754"])
    ax1.set_title("False-Positive Rate (%)")
    ax1.set_ylabel("FPR (%)")
    ax1.grid(axis="y", alpha=0.3)

    lat_vals = config_df["mean_detection_latency_s"].fillna(0.0)
    ax2.bar(config_df["config_name"], lat_vals, color=["#6c757d", "#0d6efd", "#198754"])
    ax2.set_title("Mean Detection Latency (s)")
    ax2.set_ylabel("Latency (seconds)")
    ax2.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "fpr_latency_comparison.png")
    plt.close(fig)

    # 3. Attack-Wise Detection in Config_B
    b_atk = attack_df[attack_df["config_name"] == "Config_B"].copy()
    if not b_atk.empty:
        b_atk["label"] = b_atk["scenario_id"] + " (" + b_atk["attack_id"] + ")"
        fig, ax = plt.subplots(figsize=(9, 4.5))
        colors = ["#198754" if d else "#dc3545" for d in b_atk["detected"]]
        lat_plot = b_atk["detection_latency_s"].fillna(0.0)
        ax.barh(b_atk["label"], lat_plot, color=colors)
        ax.set_xlabel("Detection Latency (s) [Green = Detected, Red = Undetected]")
        ax.set_title("Config_B Attack-Wise Detection & Latency (Held-out Seed 202)")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        fig.savefig(out / "attack_wise_detection.png")
        plt.close(fig)

    # 4. CPU & Memory Overhead Comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4))
    ax1.bar(config_df["config_name"], config_df["cpu_time_s"], color=["#6c757d", "#0d6efd", "#198754"])
    ax1.set_title("Total CPU Time (s)")
    ax1.set_ylabel("CPU Seconds")
    ax1.grid(axis="y", alpha=0.3)

    ax2.bar(config_df["config_name"], config_df["peak_rss_mb"], color=["#6c757d", "#0d6efd", "#198754"])
    ax2.set_title("Peak Process RSS Memory (MB)")
    ax2.set_ylabel("Memory (MB)")
    ax2.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "overhead_comparison.png")
    plt.close(fig)

    # 5. Confusion Matrices
    n_cfg = len(cm_df)
    fig, axes = plt.subplots(1, n_cfg, figsize=(4 * n_cfg, 3.6))
    if n_cfg == 1:
        axes = [axes]
    for ax, (_, row) in zip(axes, cm_df.iterrows()):
        mat = np.array([[row["tn"], row["fp"]], [row["fn"], row["tp"]]], dtype=int)
        ax.imshow(mat, cmap="Blues")
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Pred Normal", "Pred Attack"])
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["True Normal", "True Attack"])
        ax.set_title(str(row["config_name"]))
        for r in range(2):
            for c in range(2):
                ax.text(c, r, str(mat[r, c]), ha="center", va="center", color="black", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "confusion_matrices.png")
    plt.close(fig)
