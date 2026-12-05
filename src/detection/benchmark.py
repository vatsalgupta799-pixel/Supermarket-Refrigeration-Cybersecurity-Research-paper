"""Detector benchmarking across IsolationForest, OneClassSVM, LOF, and Physics Residuals."""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from src.detection.network_detector import NETWORK_FEATURE_COLS, extract_network_window_features
from src.detection.process_detector import PROCESS_FEATURE_COLS, extract_process_features
from src.simulator.refrigeration import ZoneConfig, load_simulation_config


def _build_model(model_name: str, random_state: int = 42):
    if model_name == "IsolationForest":
        return IsolationForest(n_estimators=100, contamination=0.01, random_state=random_state)
    if model_name == "OneClassSVM":
        return OneClassSVM(kernel="rbf", nu=0.01, gamma="scale")
    if model_name == "LocalOutlierFactor":
        return LocalOutlierFactor(n_neighbors=20, novelty=True, contamination=0.01)
    raise ValueError(f"Unsupported model_name: {model_name}")


class BenchmarkNetworkDetector:
    """Unified network detector supporting IF, OCSVM, and LOF."""

    def __init__(self, model_name: str = "IsolationForest", random_state: int = 42, window_seconds: int = 5) -> None:
        self.model_name = model_name
        self.random_state = random_state
        self.window_seconds = window_seconds
        self.scaler = StandardScaler()
        self.model = _build_model(model_name, random_state=random_state)
        self.threshold: float = 0.0

    def fit_and_calibrate(
        self,
        train_net_df: pd.DataFrame,
        val_net_df: pd.DataFrame,
        duration_seconds: int = 600,
        fpr_quantile: float = 0.01,
    ) -> float:
        tr_feats = extract_network_window_features(train_net_df, duration_seconds, self.window_seconds)
        X_tr = self.scaler.fit_transform(tr_feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float))
        self.model.fit(X_tr)

        val_feats = extract_network_window_features(val_net_df, duration_seconds, self.window_seconds)
        X_val = self.scaler.transform(val_feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float))
        val_scores = self.model.decision_function(X_val)
        self.threshold = min(0.0, float(np.quantile(val_scores, fpr_quantile)))
        return self.threshold

    def detect(self, net_df: pd.DataFrame, duration_seconds: int = 600) -> pd.DataFrame:
        feats = extract_network_window_features(net_df, duration_seconds, self.window_seconds)
        X_scaled = self.scaler.transform(feats[NETWORK_FEATURE_COLS].to_numpy(dtype=float))
        scores = self.model.decision_function(X_scaled)
        feats["net_score"] = scores
        feats["net_scaled"] = list(X_scaled)

        anoms: List[bool] = []
        reasons: List[str] = []
        for i, row in feats.iterrows():
            parts: List[str] = []
            if int(row["auth_failures"]) > 0:
                parts.append(f"auth_failures={int(row['auth_failures'])}")
            if int(row["acl_denials"]) > 0:
                parts.append(f"acl_or_net_denials={int(row['acl_denials'])}")
            if float(scores[i]) < self.threshold:
                parts.append(f"{self.model_name}_score={float(scores[i]):.3f}<{self.threshold:.3f}")
            anoms.append(len(parts) > 0)
            reasons.append(";".join(parts))

        feats["net_anomaly"] = anoms
        feats["net_reason"] = reasons
        return feats


class BenchmarkProcessDetector:
    """Unified per-zone process detector supporting IF, OCSVM, LOF, and PhysicsOnly."""

    def __init__(
        self,
        model_name: str = "IsolationForest",
        config_path: str = "configs/scenarios_v2.yaml",
        random_state: int = 42,
    ) -> None:
        self.model_name = model_name
        self.random_state = random_state
        raw = load_simulation_config(config_path)
        self.ambient_temp_c = float(raw["simulation"]["ambient_temp_c"])
        self.zone_configs: Dict[str, ZoneConfig] = {
            zid: ZoneConfig(zone_id=zid, **zdata) for zid, zdata in raw["zones"].items()
        }
        self.scalers: Dict[str, StandardScaler] = {}
        self.models: Dict[str, object] = {}
        self.thresholds: Dict[str, float] = {}

    def fit_and_calibrate(
        self,
        train_tel_df: pd.DataFrame,
        val_tel_df: pd.DataFrame,
        fpr_quantile: float = 0.005,
    ) -> Dict[str, float]:
        tr_feats = extract_process_features(train_tel_df, self.zone_configs, self.ambient_temp_c)
        val_feats = extract_process_features(val_tel_df, self.zone_configs, self.ambient_temp_c)

        for zid, zdf in tr_feats.groupby("zone_id"):
            zid_s = str(zid)
            scaler = StandardScaler()
            X_tr = scaler.fit_transform(zdf[PROCESS_FEATURE_COLS].to_numpy(dtype=float))
            self.scalers[zid_s] = scaler

            if self.model_name == "PhysicsOnly":
                self.models[zid_s] = None
                self.thresholds[zid_s] = 0.0
                continue

            model = _build_model(self.model_name, random_state=self.random_state)
            model.fit(X_tr)
            self.models[zid_s] = model

            vz = val_feats[val_feats["zone_id"] == zid_s]
            X_val = scaler.transform(vz[PROCESS_FEATURE_COLS].to_numpy(dtype=float))
            v_scores = model.decision_function(X_val)
            self.thresholds[zid_s] = min(0.0, float(np.quantile(v_scores, fpr_quantile)))

        return dict(self.thresholds)

    def detect(self, tel_df: pd.DataFrame) -> pd.DataFrame:
        feats = extract_process_features(tel_df, self.zone_configs, self.ambient_temp_c)
        proc_scores = np.zeros(len(feats), dtype=float)
        proc_anoms = np.zeros(len(feats), dtype=bool)
        proc_reasons: List[str] = [""] * len(feats)
        scaled_rows: List[List[float]] = [[] for _ in range(len(feats))]

        for zid, idxs in feats.groupby("zone_id").groups.items():
            zid_s = str(zid)
            idx_list = list(idxs)
            X_scaled = self.scalers[zid_s].transform(
                feats.loc[idx_list, PROCESS_FEATURE_COLS].to_numpy(dtype=float)
            )
            model = self.models[zid_s]
            scores = np.zeros(len(idx_list), dtype=float) if model is None else model.decision_function(X_scaled)
            thresh = self.thresholds[zid_s]

            for pos, row_idx in enumerate(idx_list):
                row = feats.loc[row_idx]
                score = float(scores[pos])
                proc_scores[row_idx] = score
                scaled_rows[row_idx] = X_scaled[pos].tolist()

                parts: List[str] = []
                if bool(row["state_inconsistent"]):
                    parts.append("compressor_state_inconsistent")
                if float(row["rolling_temp_std_10s"]) < 0.005:
                    parts.append(f"frozen_sensor_std={float(row['rolling_temp_std_10s']):.4f}")
                if abs(float(row["temp_error"])) > 3.5:
                    parts.append(f"large_temp_error={float(row['temp_error']):.2f}")
                if model is not None and score < thresh:
                    parts.append(f"{self.model_name}_score={score:.3f}<{thresh:.3f}")

                proc_anoms[row_idx] = len(parts) > 0
                proc_reasons[row_idx] = ";".join(parts)

        feats["proc_score"] = proc_scores
        feats["proc_anomaly"] = proc_anoms
        feats["proc_reason"] = proc_reasons
        feats["proc_scaled"] = scaled_rows
        return feats
