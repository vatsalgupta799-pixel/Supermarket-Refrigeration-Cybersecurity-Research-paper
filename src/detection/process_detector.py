"""Process-aware anomaly detector combining physics residuals and IsolationForest.

Strictly causal: uses ONLY reported telemetry and equipment state at tick <= t.
Never reads physical_temp_c (ground truth) or attack labels as detector inputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from src.simulator.refrigeration import ZoneConfig, load_simulation_config

PROCESS_FEATURE_COLS: List[str] = [
    "temp_error",
    "dT_dt",
    "power_kw",
    "compressor_on",
    "defrost_on",
    "physics_residual",
    "rolling_temp_std_10s",
]


@dataclass
class ProcessAlert:
    ts: float
    tick: int
    zone_id: str
    detector: str
    score: float
    reason: str


def _expected_delta_t(
    reported_temp_c: float,
    compressor_on: bool,
    defrost_on: bool,
    cfg: ZoneConfig,
    ambient_temp_c: float = 22.0,
    dt_seconds: float = 1.0,
) -> float:
    temp_diff = ambient_temp_c - reported_temp_c
    delta_t = cfg.ambient_heat_coeff * temp_diff * dt_seconds
    if compressor_on and not defrost_on:
        delta_t -= cfg.cooling_rate_c_per_s * dt_seconds
    if defrost_on:
        delta_t += cfg.defrost_heat_c_per_s * dt_seconds
    return delta_t


def extract_process_features(
    telemetry_df: pd.DataFrame,
    zone_configs: Dict[str, ZoneConfig],
    ambient_temp_c: float = 22.0,
) -> pd.DataFrame:
    """Extract causal process & physics-residual features from reported telemetry."""
    parts: List[pd.DataFrame] = []

    for zone_id, zdf in telemetry_df.groupby("zone_id"):
        zdf = zdf.sort_values("tick").copy().reset_index(drop=True)
        cfg = zone_configs[str(zone_id)]

        rep_t = zdf["reported_temp_c"].to_numpy(dtype=float)
        sp = zdf["setpoint_c"].to_numpy(dtype=float)
        comp = zdf["compressor_on"].to_numpy(dtype=bool)
        defr = zdf["defrost_on"].to_numpy(dtype=bool)
        door = zdf["door_open"].to_numpy(dtype=bool)

        n = len(zdf)
        dT_dt = np.zeros(n, dtype=float)
        phys_res = np.zeros(n, dtype=float)
        roll_std = np.zeros(n, dtype=float)
        state_inconsistent = np.zeros(n, dtype=bool)
        sp_jump = np.zeros(n, dtype=bool)

        for i in range(n):
            if i > 0:
                obs_dt = rep_t[i] - rep_t[i - 1]
                dT_dt[i] = obs_dt
                exp_dt = _expected_delta_t(
                    reported_temp_c=rep_t[i - 1],
                    compressor_on=bool(comp[i]),
                    defrost_on=bool(defr[i]),
                    cfg=cfg,
                    ambient_temp_c=ambient_temp_c,
                )
                # Door-open events cause expected warming; discount residual when door is open
                if door[i]:
                    phys_res[i] = 0.0
                else:
                    phys_res[i] = abs(obs_dt - exp_dt)

                if abs(sp[i] - sp[i - 1]) > 1e-6:
                    sp_jump[i] = True

            # Causal 10-tick rolling std of reported temperature (catches frozen/spoofed sensors)
            w_start = max(0, i - 9)
            if i - w_start + 1 >= 5:
                roll_std[i] = float(np.std(rep_t[w_start : i + 1]))
            else:
                roll_std[i] = cfg.sensor_noise_std_c

            # Control-logic consistency: if temp > setpoint + deadband and not defrosting,
            # compressor should be ON.
            if (rep_t[i] > sp[i] + cfg.deadband_c + 0.5) and (not comp[i]) and (not defr[i]):
                state_inconsistent[i] = True

        zdf["temp_error"] = rep_t - sp
        zdf["dT_dt"] = dT_dt
        zdf["compressor_on"] = comp.astype(float)
        zdf["defrost_on"] = defr.astype(float)
        zdf["physics_residual"] = phys_res
        zdf["rolling_temp_std_10s"] = roll_std
        zdf["state_inconsistent"] = state_inconsistent
        zdf["setpoint_jump"] = sp_jump
        parts.append(zdf)

    return pd.concat(parts, ignore_index=True)


class ProcessAwareDetector:
    """Combines per-zone IsolationForest with physics-residual & state checks."""

    def __init__(
        self,
        config_path: str = "configs/scenarios.yaml",
        contamination: float = 0.01,
        random_state: int = 42,
    ) -> None:
        raw = load_simulation_config(config_path)
        self.ambient_temp_c = float(raw["simulation"]["ambient_temp_c"])
        self.zone_configs: Dict[str, ZoneConfig] = {
            zid: ZoneConfig(zone_id=zid, **zdata) for zid, zdata in raw["zones"].items()
        }
        self.contamination = contamination
        self.random_state = random_state

        self.scalers: Dict[str, StandardScaler] = {}
        self.models: Dict[str, IsolationForest] = {}
        self.thresholds: Dict[str, float] = {}
        self.is_fitted: bool = False

    def fit(self, normal_tel_df: pd.DataFrame) -> "ProcessAwareDetector":
        feats = extract_process_features(
            normal_tel_df, self.zone_configs, ambient_temp_c=self.ambient_temp_c
        )
        for zid, zdf in feats.groupby("zone_id"):
            zid_s = str(zid)
            scaler = StandardScaler()
            model = IsolationForest(
                n_estimators=100,
                contamination=self.contamination,
                random_state=self.random_state,
            )
            X = zdf[PROCESS_FEATURE_COLS].to_numpy(dtype=float)
            X_scaled = scaler.fit_transform(X)
            model.fit(X_scaled)
            scores = model.decision_function(X_scaled)

            self.scalers[zid_s] = scaler
            self.models[zid_s] = model
            self.thresholds[zid_s] = float(np.quantile(scores, self.contamination))

        self.is_fitted = True
        return self

    def calibrate_thresholds(
        self,
        val_normal_tel_df: pd.DataFrame,
        fpr_quantile: float = 0.005,
    ) -> Dict[str, float]:
        """Calibrate per-zone thresholds on independent normal validation telemetry."""
        if not self.is_fitted:
            raise RuntimeError("ProcessAwareDetector must be fitted before calibration.")
        feats = extract_process_features(
            val_normal_tel_df, self.zone_configs, ambient_temp_c=self.ambient_temp_c
        )
        for zid, zdf in feats.groupby("zone_id"):
            zid_s = str(zid)
            X_scaled = self.scalers[zid_s].transform(zdf[PROCESS_FEATURE_COLS].to_numpy(dtype=float))
            scores = self.models[zid_s].decision_function(X_scaled)
            self.thresholds[zid_s] = min(0.0, float(np.quantile(scores, fpr_quantile)))
        return dict(self.thresholds)

    def detect(self, telemetry_df: pd.DataFrame) -> Tuple[pd.DataFrame, List[ProcessAlert]]:
        if not self.is_fitted:
            raise RuntimeError("ProcessAwareDetector is not fitted.")

        feats = extract_process_features(
            telemetry_df, self.zone_configs, ambient_temp_c=self.ambient_temp_c
        )
        alerts: List[ProcessAlert] = []
        proc_scores = np.zeros(len(feats), dtype=float)
        proc_anoms = np.zeros(len(feats), dtype=bool)
        proc_reasons: List[str] = [""] * len(feats)

        for zid, idxs in feats.groupby("zone_id").groups.items():
            zid_s = str(zid)
            idx_list = list(idxs)
            X_scaled = self.scalers[zid_s].transform(
                feats.loc[idx_list, PROCESS_FEATURE_COLS].to_numpy(dtype=float)
            )
            scores = self.models[zid_s].decision_function(X_scaled)
            thresh = self.thresholds[zid_s]

            for pos, row_idx in enumerate(idx_list):
                row = feats.loc[row_idx]
                score = float(scores[pos])
                proc_scores[row_idx] = score

                parts: List[str] = []
                if bool(row["state_inconsistent"]):
                    parts.append("compressor_state_inconsistent")
                if float(row["rolling_temp_std_10s"]) < 0.005:
                    parts.append(f"frozen_sensor_std={float(row['rolling_temp_std_10s']):.4f}")
                if abs(float(row["temp_error"])) > 3.5:
                    parts.append(f"large_temp_error={float(row['temp_error']):.2f}")
                if score < thresh:
                    parts.append(f"iforest_score={score:.3f}<{thresh:.3f}")

                is_anom = len(parts) > 0
                proc_anoms[row_idx] = is_anom
                reason_str = ";".join(parts)
                proc_reasons[row_idx] = reason_str

                if is_anom:
                    alerts.append(
                        ProcessAlert(
                            ts=float(row["ts"]),
                            tick=int(row["tick"]),
                            zone_id=zid_s,
                            detector="PROCESS",
                            score=score,
                            reason=reason_str,
                        )
                    )

        feats["proc_score"] = proc_scores
        feats["proc_anomaly"] = proc_anoms
        feats["proc_reason"] = proc_reasons
        return feats, alerts
