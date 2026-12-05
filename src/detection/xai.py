"""Explainable AI (XAI) module: SHAP for IsolationForest + Permutation/Physics evidence.

Explicitly checks model compatibility before selecting an explainer and never
silently substitutes explanation methods.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import shap
from sklearn.ensemble import IsolationForest


@dataclass
class AlertExplanation:
    """Structured explanation record for an alerted tick/incident."""

    tick: int
    zone_id: str
    layer: str  # NETWORK | PROCESS
    model_name: str
    explainer_method: str  # shap.TreeExplainer | permutation_perturbation | physics_rules
    top_features: List[Tuple[str, float]]
    physics_evidence: List[str]
    latency_ms: float
    completeness: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AlertExplainer:
    """Generates on-demand feature-level and physics-rule explanations for alerts."""

    def __init__(self, feature_names: List[str], model: Optional[object], model_name: str) -> None:
        self.feature_names = feature_names
        self.model = model
        self.model_name = model_name

        if isinstance(model, IsolationForest):
            self.explainer_method = "shap.TreeExplainer"
            self._tree_explainer: Optional[shap.TreeExplainer] = shap.TreeExplainer(model)
        elif model is not None:
            self.explainer_method = "permutation_perturbation"
            self._tree_explainer = None
        else:
            self.explainer_method = "physics_rules"
            self._tree_explainer = None

    def explain_sample(
        self,
        x_scaled: np.ndarray,
        tick: int,
        zone_id: str,
        layer: str,
        reason_str: str,
        top_k: int = 3,
    ) -> AlertExplanation:
        """Compute feature attributions for a single scaled sample."""
        t0 = time.perf_counter()
        x_2d = np.asarray(x_scaled, dtype=float).reshape(1, -1)
        physics_ev = [p for p in reason_str.split(";") if p]

        attributions: List[Tuple[str, float]] = []
        if self._tree_explainer is not None:
            vals = self._tree_explainer.shap_values(x_2d)
            arr = np.asarray(vals, dtype=float).reshape(-1)
            # Negative SHAP values push IsolationForest decision_function toward anomaly
            ranked = sorted(
                zip(self.feature_names, arr.tolist()),
                key=lambda item: abs(item[1]),
                reverse=True,
            )
            attributions = [(name, round(float(val), 4)) for name, val in ranked[:top_k]]
        elif self.model is not None:
            # Model-agnostic zero-mean perturbation in standardized feature space
            base_score = float(self.model.decision_function(x_2d)[0])
            deltas: List[Tuple[str, float]] = []
            for j, fname in enumerate(self.feature_names):
                x_pert = x_2d.copy()
                x_pert[0, j] = 0.0  # Standardized training mean
                new_score = float(self.model.decision_function(x_pert)[0])
                deltas.append((fname, round(base_score - new_score, 4)))
            attributions = sorted(deltas, key=lambda item: abs(item[1]), reverse=True)[:top_k]

        latency_ms = (time.perf_counter() - t0) * 1000.0
        completeness = 1.0 if (attributions or physics_ev) else 0.0

        return AlertExplanation(
            tick=tick,
            zone_id=zone_id,
            layer=layer,
            model_name=self.model_name,
            explainer_method=self.explainer_method,
            top_features=attributions,
            physics_evidence=physics_ev,
            latency_ms=round(latency_ms, 3),
            completeness=completeness,
        )
