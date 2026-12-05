"""Network-based anomaly detector using sliding-window MQTT features and IsolationForest."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

NETWORK_FEATURE_COLS: List[str] = [
    "msg_rate",
    "cmd_rate",
    "unique_topics",
    "inter_arrival_mean",
    "inter_arrival_std",
    "auth_failures",
    "acl_denials",
    "payload_bytes_mean",
]


@dataclass
class NetworkAlert:
    ts: float
    tick: int
    detector: str
    score: float
    reason: str
    auth_failures: int
    acl_denials: int
    msg_rate: float


def extract_network_window_features(
    net_df: pd.DataFrame,
    duration_seconds: int = 600,
    window_seconds: int = 5,
) -> pd.DataFrame:
    """Extract causal sliding-window features [t - window_seconds + 1, t] for t=1..duration."""
    if net_df.empty:
        rows = []
        for tick in range(1, duration_seconds + 1):
            rows.append(
                {
                    "tick": tick,
                    "ts": float(tick),
                    **{col: 0.0 for col in NETWORK_FEATURE_COLS},
                }
            )
        return pd.DataFrame(rows)

    df = net_df.sort_values("ts").reset_index(drop=True)
    ts_arr = df["ts"].to_numpy(dtype=float)
    actions = df["action"].to_numpy()
    topics = df["topic"].astype(str).to_numpy()
    payloads = df["payload_bytes"].to_numpy(dtype=float)

    rows: List[Dict[str, Any]] = []
    for tick in range(1, duration_seconds + 1):
        t_end = float(tick) + 0.999999
        t_start = float(max(0, tick - window_seconds))
        lo = int(np.searchsorted(ts_arr, t_start, side="left"))
        hi = int(np.searchsorted(ts_arr, t_end, side="right"))

        w_ts = ts_arr[lo:hi]
        w_act = actions[lo:hi]
        w_top = topics[lo:hi]
        w_pay = payloads[lo:hi]

        n = len(w_ts)
        if n > 1:
            diffs = np.diff(w_ts)
            ia_mean = float(np.mean(diffs))
            ia_std = float(np.std(diffs))
        elif n == 1:
            ia_mean = float(window_seconds)
            ia_std = 0.0
        else:
            ia_mean = float(window_seconds)
            ia_std = 0.0

        cmd_count = int(sum(1 for t, a in zip(w_top, w_act) if "/command" in t and a == "publish"))
        auth_fail = int(np.sum(w_act == "auth_failure"))
        acl_deny = int(np.sum((w_act == "acl_denial") | (w_act == "network_blocked")))
        uniq_topics = int(len(set(w_top) - {""}))

        eff_win = float(min(tick, window_seconds))
        rows.append(
            {
                "tick": tick,
                "ts": float(tick),
                "msg_rate": float(n) / eff_win,
                "cmd_rate": float(cmd_count) / eff_win,
                "unique_topics": float(uniq_topics),
                "inter_arrival_mean": ia_mean,
                "inter_arrival_std": ia_std,
                "auth_failures": float(auth_fail),
                "acl_denials": float(acl_deny),
                "payload_bytes_mean": float(np.mean(w_pay)) if n > 0 else 0.0,
            }
        )

    return pd.DataFrame(rows)


class NetworkAnomalyDetector:
    """IsolationForest + security-event detector for MQTT network traffic."""

    def __init__(
        self,
        contamination: float = 0.01,
        random_state: int = 42,
        window_seconds: int = 5,
    ) -> None:
        self.contamination = contamination
        self.random_state = random_state
        self.window_seconds = window_seconds
        self.scaler = StandardScaler()
        self.model = IsolationForest(
            n_estimators=100,
            contamination=contamination,
            random_state=random_state,
        )
        self.threshold: float = 0.0
        self.is_fitted: bool = False

    def fit(self, normal_net_df: pd.DataFrame, duration_seconds: int = 600) -> "NetworkAnomalyDetector":
        feats = extract_network_window_features(
            normal_net_df, duration_seconds=duration_seconds, window_seconds=self.window_seconds
        )
        X = feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        train_scores = self.model.decision_function(X_scaled)
        self.threshold = float(np.quantile(train_scores, self.contamination))
        self.is_fitted = True
        return self

    def calibrate_threshold(
        self,
        val_normal_net_df: pd.DataFrame,
        duration_seconds: int = 600,
        fpr_quantile: float = 0.01,
    ) -> float:
        """Calibrate decision threshold on an independent normal validation run."""
        if not self.is_fitted:
            raise RuntimeError("Detector must be fitted before calibration.")
        feats = extract_network_window_features(
            val_normal_net_df, duration_seconds=duration_seconds, window_seconds=self.window_seconds
        )
        X_scaled = self.scaler.transform(feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float))
        scores = self.model.decision_function(X_scaled)
        self.threshold = min(0.0, float(np.quantile(scores, fpr_quantile)))
        return self.threshold

    def detect(
        self,
        net_df: pd.DataFrame,
        duration_seconds: int = 600,
    ) -> Tuple[pd.DataFrame, List[NetworkAlert]]:
        """Score each tick causally and emit NetworkAlert objects."""
        if not self.is_fitted:
            raise RuntimeError("NetworkAnomalyDetector is not fitted.")

        feats = extract_network_window_features(
            net_df, duration_seconds=duration_seconds, window_seconds=self.window_seconds
        )
        X_scaled = self.scaler.transform(feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float))
        scores = self.model.decision_function(X_scaled)
        feats["net_score"] = scores

        alerts: List[NetworkAlert] = []
        is_anom_list: List[bool] = []
        reasons: List[str] = []

        for idx, row in feats.iterrows():
            score = float(row["net_score"])
            auth_f = int(row["auth_failures"])
            acl_d = int(row["acl_denials"])
            msg_r = float(row["msg_rate"])

            reason_parts: List[str] = []
            if auth_f > 0:
                reason_parts.append(f"auth_failures={auth_f}")
            if acl_d > 0:
                reason_parts.append(f"acl_or_net_denials={acl_d}")
            if score < self.threshold:
                reason_parts.append(f"iforest_score={score:.3f}<{self.threshold:.3f}")

            is_anom = len(reason_parts) > 0
            is_anom_list.append(is_anom)
            reason_str = ";".join(reason_parts)
            reasons.append(reason_str)

            if is_anom:
                alerts.append(
                    NetworkAlert(
                        ts=float(row["ts"]),
                        tick=int(row["tick"]),
                        detector="NETWORK",
                        score=score,
                        reason=reason_str,
                        auth_failures=auth_f,
                        acl_denials=acl_d,
                        msg_rate=msg_r,
                    )
                )

        feats["net_anomaly"] = is_anom_list
        feats["net_reason"] = reasons
        return feats, alerts
