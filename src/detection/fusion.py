"""Detection fusion and incident correlation engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Set, Tuple

import pandas as pd


@dataclass
class Incident:
    """Deduplicated security incident correlated from network and process alerts."""

    incident_id: int
    start_tick: int
    end_tick: int
    start_ts: float
    end_ts: float
    attribution: str  # NETWORK | PROCESS | BOTH
    alert_ticks: int
    zones_affected: str
    sample_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def correlate_alerts(
    net_feats: pd.DataFrame,
    proc_feats: pd.DataFrame,
    merge_gap_ticks: int = 5,
) -> Tuple[pd.DataFrame, List[Incident]]:
    """Fuse per-tick network and process alerts and correlate into incidents."""
    net_by_tick = net_feats.set_index("tick")

    proc_grouped = proc_feats.groupby("tick").agg(
        proc_anomaly=("proc_anomaly", "any"),
        proc_zones=("zone_id", lambda s: ",".join(sorted(set(s[proc_feats.loc[s.index, "proc_anomaly"]])))),
        proc_reason=("proc_reason", lambda s: ";".join(r for r in s if r)),
    )

    ticks = sorted(net_by_tick.index.tolist())
    fused_rows: List[Dict[str, Any]] = []

    for tick in ticks:
        n_row = net_by_tick.loc[tick]
        n_anom = bool(n_row["net_anomaly"])
        n_reason = str(n_row["net_reason"])

        if tick in proc_grouped.index:
            p_row = proc_grouped.loc[tick]
            p_anom = bool(p_row["proc_anomaly"])
            p_zones = str(p_row["proc_zones"])
            p_reason = str(p_row["proc_reason"])
        else:
            p_anom = False
            p_zones = ""
            p_reason = ""

        if n_anom and p_anom:
            attr = "BOTH"
        elif n_anom:
            attr = "NETWORK"
        elif p_anom:
            attr = "PROCESS"
        else:
            attr = "NONE"

        fused_rows.append(
            {
                "tick": int(tick),
                "ts": float(n_row["ts"]),
                "net_anomaly": n_anom,
                "proc_anomaly": p_anom,
                "fused_anomaly": n_anom or p_anom,
                "attribution": attr,
                "proc_zones": p_zones,
                "reason": "|".join(r for r in (n_reason, p_reason) if r),
            }
        )

    fused_df = pd.DataFrame(fused_rows)

    # Correlate adjacent/nearby anomalous ticks into deduplicated incidents
    incidents: List[Incident] = []
    cur_start: int | None = None
    cur_end: int | None = None
    cur_attrs: Set[str] = set()
    cur_zones: Set[str] = set()
    cur_reasons: List[str] = []
    cur_ticks = 0

    def _flush() -> None:
        nonlocal cur_start, cur_end, cur_attrs, cur_zones, cur_reasons, cur_ticks
        if cur_start is None or cur_end is None:
            return
        if "BOTH" in cur_attrs or ("NETWORK" in cur_attrs and "PROCESS" in cur_attrs):
            final_attr = "BOTH"
        elif "NETWORK" in cur_attrs:
            final_attr = "NETWORK"
        else:
            final_attr = "PROCESS"

        incidents.append(
            Incident(
                incident_id=len(incidents) + 1,
                start_tick=cur_start,
                end_tick=cur_end,
                start_ts=float(cur_start),
                end_ts=float(cur_end),
                attribution=final_attr,
                alert_ticks=cur_ticks,
                zones_affected=",".join(sorted(z for z in cur_zones if z)),
                sample_reason=cur_reasons[0] if cur_reasons else "",
            )
        )
        cur_start = None
        cur_end = None
        cur_attrs = set()
        cur_zones = set()
        cur_reasons = []
        cur_ticks = 0

    for row in fused_rows:
        if not row["fused_anomaly"]:
            continue
        t = int(row["tick"])
        if cur_end is not None and (t - cur_end) > merge_gap_ticks:
            _flush()

        if cur_start is None:
            cur_start = t
        cur_end = t
        cur_ticks += 1
        cur_attrs.add(row["attribution"])
        if row["proc_zones"]:
            cur_zones.update(row["proc_zones"].split(","))
        if row["reason"] and len(cur_reasons) < 3:
            cur_reasons.append(row["reason"])

    _flush()
    return fused_df, incidents
