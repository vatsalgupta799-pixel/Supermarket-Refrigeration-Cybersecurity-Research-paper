"""Cyber-physical resilience metrics evaluator for Phase 8."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from src.simulator.refrigeration import ZoneConfig


def compute_resilience_metrics(
    tel_df: pd.DataFrame,
    zone_configs: Dict[str, ZoneConfig],
    attacks: List[Dict[str, Any]],
    containment_ticks: int = 0,
    is_attack_scenario: bool = True,
) -> Dict[str, Any]:
    """Compute physical safety violation duration, max deviation, recovery time, and availability."""
    total_ticks = int(tel_df["tick"].nunique()) if not tel_df.empty else 0

    violation_ticks = 0
    max_dev = 0.0

    for zid, zdf in tel_df.groupby("zone_id"):
        cfg = zone_configs[str(zid)]
        phys = zdf["physical_temp_c"].to_numpy(dtype=float)
        above = np.maximum(0.0, phys - cfg.safe_max_c)
        below = np.maximum(0.0, cfg.safe_min_c - phys)
        devs = np.maximum(above, below)
        max_dev = max(max_dev, float(np.max(devs)) if len(devs) > 0 else 0.0)
        violation_ticks += int(np.sum(~zdf["in_safe_range"].to_numpy(dtype=bool)))

    # Recovery time: ticks from first attack start until all zones stay in safe range
    recovery_time_s = 0.0
    if attacks and not tel_df.empty:
        first_start = min(int(a["start_tick"]) for a in attacks)
        by_tick = tel_df.groupby("tick")["in_safe_range"].all()
        post = by_tick.loc[by_tick.index >= first_start]
        unsafe_ticks = post[~post].index.tolist()
        if unsafe_ticks:
            last_unsafe = max(unsafe_ticks)
            recovery_time_s = float(last_unsafe - first_start + 1)

    # Equipment availability: 1.0 minus fraction of spurious containment ticks in non-attack scenarios
    if not is_attack_scenario and total_ticks > 0:
        availability = max(0.0, 1.0 - float(containment_ticks) / float(total_ticks))
    else:
        availability = 1.0

    return {
        "safety_violation_duration_s": int(violation_ticks),
        "max_temp_deviation_c": round(float(max_dev), 4),
        "recovery_time_s": round(float(recovery_time_s), 2),
        "equipment_availability": round(float(availability), 4),
    }
