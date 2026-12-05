"""Transparent Risk-Adaptive Decision Engine: R = f(L, I, E, C)."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from typing import Any, Deque, Dict

from src.security.gateway import DEFAULT_ZONE_BOUNDS

ZONE_CRITICALITY: Dict[str, float] = {
    "frozen_meat": 1.0,
    "chilled_dairy": 0.8,
    "fresh_produce": 0.6,
}


@dataclass(frozen=True)
class RiskWeights:
    """Normalized weights for Likelihood, Impact, Exposure, Criticality."""

    likelihood: float = 0.30
    impact: float = 0.30
    exposure: float = 0.20
    criticality: float = 0.20

    def validate(self) -> None:
        total = self.likelihood + self.impact + self.exposure + self.criticality
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Risk weights must sum to 1.0, got {total}")


@dataclass
class RiskDecision:
    tick: int
    zone_id: str
    attribution: str
    likelihood: float
    impact: float
    exposure: float
    criticality: float
    edge_dwell_ticks: int
    rolling_anom_count: int
    risk_score: float
    risk_tier: str  # Low | Medium | High | Critical
    recommended_action: str
    critical_streak: int
    containment_triggered: bool
    triggering_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RiskAdaptiveEngine:
    """Computes R(L, I, E, C), rolling boundary-dwell & defrost context, and persistence."""

    def __init__(
        self,
        weights: RiskWeights = RiskWeights(),
        persistence_k: int = 3,
        edge_proximity_c: float = 0.5,
        edge_dwell_threshold: int = 20,
        edge_window_s: int = 60,
        anom_window_s: int = 30,
        min_rolling_anoms: int = 4,
    ) -> None:
        weights.validate()
        self.weights = weights
        self.persistence_k = int(persistence_k)
        self.edge_proximity_c = float(edge_proximity_c)
        self.edge_dwell_threshold = int(edge_dwell_threshold)
        self.edge_window_s = int(edge_window_s)
        self.anom_window_s = int(anom_window_s)
        self.min_rolling_anoms = int(min_rolling_anoms)

        self._critical_windows: Dict[str, Deque[int]] = {}
        self._edge_windows: Dict[str, Deque[int]] = {}
        self._anom_windows: Dict[str, Deque[int]] = {}

    def reset(self) -> None:
        self._critical_windows.clear()
        self._edge_windows.clear()
        self._anom_windows.clear()

    def _is_near_or_beyond_boundary(self, zone_id: str, reported_temp_c: float) -> bool:
        low, high = DEFAULT_ZONE_BOUNDS.get(zone_id, (-22.0, 7.0))
        if reported_temp_c >= high - self.edge_proximity_c:
            return True
        if reported_temp_c <= low + self.edge_proximity_c:
            return True
        return False

    def evaluate_tick(
        self,
        tick: int,
        zone_id: str,
        attribution: str,
        net_reason: str,
        proc_reason: str,
        temp_error: float,
        reported_temp_c: float = 0.0,
        defrost_on: bool = False,
    ) -> RiskDecision:
        low, high = DEFAULT_ZONE_BOUNDS.get(zone_id, (-22.0, 7.0))
        near_edge = self._is_near_or_beyond_boundary(zone_id, reported_temp_c)

        edge_win = self._edge_windows.setdefault(zone_id, deque(maxlen=self.edge_window_s))
        anom_win = self._anom_windows.setdefault(zone_id, deque(maxlen=self.anom_window_s))

        # Rolling boundary exposure (excludes active defrost warming)
        edge_win.append(1 if (near_edge and not defrost_on) else 0)
        anom_win.append(1 if (attribution != "NONE" and not defrost_on) else 0)

        rolling_edge = sum(edge_win)
        rolling_anom = sum(anom_win)

        crit_win = self._critical_windows.setdefault(zone_id, deque(maxlen=20))

        if attribution == "NONE":
            crit_win.append(0)
            return RiskDecision(
                tick=tick,
                zone_id=zone_id,
                attribution="NONE",
                likelihood=0.0,
                impact=0.0,
                exposure=0.0,
                criticality=ZONE_CRITICALITY.get(zone_id, 0.7),
                edge_dwell_ticks=rolling_edge,
                rolling_anom_count=rolling_anom,
                risk_score=0.0,
                risk_tier="Low",
                recommended_action="LOG_AND_MONITOR",
                critical_streak=sum(crit_win),
                containment_triggered=False,
                triggering_reason="",
            )

        # 1. Likelihood L in [0, 1]
        if attribution == "BOTH":
            likelihood = 0.95
        elif attribution == "PROCESS":
            has_rule = any(
                k in proc_reason
                for k in ("compressor_state_inconsistent", "frozen_sensor_std", "large_temp_error")
            )
            likelihood = 0.90 if has_rule else 0.65
        else:  # NETWORK
            has_denial = ("auth_failures" in net_reason) or ("acl_or_net_denials" in net_reason)
            likelihood = 0.75 if has_denial else 0.50

        # 2. Operational Impact I in [0, 1]
        impact = min(1.0, abs(float(temp_error)) / 6.0)
        if "frozen_sensor_std" in proc_reason or "compressor_state_inconsistent" in proc_reason:
            impact = max(impact, 0.85)

        # Defrost-context discrimination:
        # Normal/extended defrost warming without network corroboration, spoofing, or severe excursion
        # is downgraded from Critical containment to High/Medium monitoring.
        severe_defrost_excursion = (reported_temp_c > high + 1.5) or (reported_temp_c < low - 1.5)
        defrost_benign_context = (
            defrost_on
            and attribution == "PROCESS"
            and "frozen_sensor_std" not in proc_reason
            and not severe_defrost_excursion
        )
        if defrost_benign_context:
            likelihood = min(likelihood, 0.55)

        # Contextual sustained rolling boundary-dwell under repeated anomalous activity (catches oscillating A8)
        dwell_active = (
            (rolling_edge >= self.edge_dwell_threshold)
            and (rolling_anom >= self.min_rolling_anoms)
            and (not defrost_on)
        )
        if dwell_active:
            dwell_excess = rolling_edge - self.edge_dwell_threshold
            dwell_impact = min(1.0, 0.70 + 0.015 * dwell_excess)
            impact = max(impact, dwell_impact)
            likelihood = max(likelihood, 0.85)

        # 3. Exposure E in [0, 1]
        if attribution in ("NETWORK", "BOTH"):
            exposure = 1.0
        elif defrost_benign_context:
            exposure = 0.45
        elif "large_temp_error" in proc_reason or dwell_active:
            exposure = 0.75
        else:
            exposure = 0.55

        # 4. Equipment Criticality C in [0, 1]
        criticality = ZONE_CRITICALITY.get(zone_id, 0.7)

        score = round(
            self.weights.likelihood * likelihood
            + self.weights.impact * impact
            + self.weights.exposure * exposure
            + self.weights.criticality * criticality,
            4,
        )

        if score >= 0.72:
            tier = "Critical"
            action = "SIMULATE_CONTAINMENT"
            crit_win.append(1)
        elif score >= 0.55:
            tier = "High"
            action = "RESTRICT_REMOTE_AND_VERIFY"
            crit_win.append(0)
        elif score >= 0.35:
            tier = "Medium"
            action = "INCREASE_MONITORING"
            crit_win.append(0)
        else:
            tier = "Low"
            action = "LOG_AND_MONITOR"
            crit_win.append(0)

        streak = sum(crit_win)
        containment = (tier == "Critical") and (streak >= self.persistence_k)

        reasons = [r for r in (net_reason, proc_reason) if r]
        if dwell_active:
            reasons.append(f"rolling_edge_60s={rolling_edge}>={self.edge_dwell_threshold};rolling_anom_30s={rolling_anom}")
        if defrost_benign_context:
            reasons.append("defrost_context_attenuated")
        trig_reason = "|".join(reasons)

        return RiskDecision(
            tick=tick,
            zone_id=zone_id,
            attribution=attribution,
            likelihood=round(likelihood, 4),
            impact=round(impact, 4),
            exposure=round(exposure, 4),
            criticality=round(criticality, 4),
            edge_dwell_ticks=rolling_edge,
            rolling_anom_count=rolling_anom,
            risk_score=score,
            risk_tier=tier,
            recommended_action=action,
            critical_streak=streak,
            containment_triggered=containment,
            triggering_reason=trig_reason,
        )
