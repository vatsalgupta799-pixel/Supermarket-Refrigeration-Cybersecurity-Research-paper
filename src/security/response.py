"""Simulated adaptive response controller for Configuration C3."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Set

from src.comms.bus import InProcessMessageBus
from src.simulator.digital_twin import DigitalTwinPlantSimulator, DigitalTwinZoneSimulator


@dataclass
class ResponseLogEntry:
    scenario_id: str
    seed: int
    zone_id: str
    tick: int
    risk_decision_tick: int
    risk_score: float
    risk_level: str
    action_taken: str
    triggering_reason: str
    details: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SimulatedResponseController:
    """Executes safe, simulated containment and safe-mode fallback on the Digital Twin."""

    def __init__(self, plant: DigitalTwinPlantSimulator, bus: InProcessMessageBus) -> None:
        self.plant = plant
        self.bus = bus
        self._baseline_setpoints: Dict[str, float] = {
            zid: z.config.setpoint_c for zid, z in plant.zones.items()
        }
        self._contained_zones: Set[str] = set()
        self.logs: List[ResponseLogEntry] = []

    def apply_containment(
        self,
        tick: int,
        zone_id: str,
        risk_score: float,
        risk_tier: str,
        scenario_id: str = "unknown",
        seed: int = 0,
        triggering_reason: str = "",
    ) -> None:
        if zone_id in self._contained_zones:
            return
        self._contained_zones.add(zone_id)

        # 1. Restore safe baseline setpoint & clear forced equipment overrides
        safe_sp = self._baseline_setpoints[zone_id]
        self.plant.apply_command(zone_id, "SET_SETPOINT", safe_sp)
        self.plant.apply_command(zone_id, "SET_COMPRESSOR", None)
        self.plant.apply_command(zone_id, "TRIGGER_DEFROST", None)

        # 2. Switch out of spoofed/drifted telemetry mode in simulation
        z = self.plant.zones[zone_id]
        z.clear_sensor_spoof()
        if isinstance(z, DigitalTwinZoneSimulator):
            z.clear_sensor_drift()

        # 3. Revoke potentially compromised hmi_local / remote_maint sessions on bus
        for cid in ("hmi_local", "remote_maint"):
            if cid in self.bus._sessions:
                del self.bus._sessions[cid]

        self.logs.append(
            ResponseLogEntry(
                scenario_id=scenario_id,
                seed=seed,
                zone_id=zone_id,
                tick=tick,
                risk_decision_tick=tick,
                risk_score=risk_score,
                risk_level=risk_tier,
                action_taken="SIMULATED_SAFE_MODE_CONTAINMENT",
                triggering_reason=triggering_reason,
                details=f"restored_setpoint={safe_sp};cleared_overrides;revoked_hmi_remote",
            )
        )
