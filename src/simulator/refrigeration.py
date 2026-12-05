"""Deterministic discrete-time supermarket refrigeration process simulator.

Maintains a strict separation between trusted physical ground-truth state
(``physical_temp_c``) and reported sensor telemetry (``reported_temp_c``) so
that sensor spoofing attacks never corrupt the physical simulation state.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import yaml


@dataclass(frozen=True)
class ZoneConfig:
    """Thermal and operational configuration for a single refrigeration zone."""

    zone_id: str
    display_name: str
    initial_temp_c: float
    setpoint_c: float
    deadband_c: float
    safe_min_c: float
    safe_max_c: float
    ambient_heat_coeff: float
    door_heat_coeff: float
    cooling_rate_c_per_s: float
    defrost_heat_c_per_s: float
    compressor_power_kw: float
    defrost_interval_s: int
    defrost_duration_s: int
    door_open_prob_per_s: float
    door_open_duration_s: int
    sensor_noise_std_c: float


@dataclass
class TelemetryRecord:
    """Single-tick telemetry and ground-truth audit record for one zone."""

    ts: float
    tick: int
    zone_id: str
    seq: int
    reported_temp_c: float
    physical_temp_c: float
    setpoint_c: float
    compressor_on: bool
    defrost_on: bool
    door_open: bool
    power_kw: float
    in_safe_range: bool
    is_spoofed: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ZoneSimulator:
    """Discrete-time thermal and control simulator for one refrigeration zone."""

    def __init__(self, config: ZoneConfig, seed: int = 42, start_ts: float = 0.0) -> None:
        self.config = config
        self._rng = np.random.default_rng(seed)
        self.start_ts = start_ts

        # Trusted physical ground-truth state
        self.tick: int = 0
        self.seq: int = 0
        self.physical_temp_c: float = config.initial_temp_c
        self.setpoint_c: float = config.setpoint_c
        self.compressor_on: bool = config.initial_temp_c > config.setpoint_c
        self.defrost_on: bool = False
        self.door_open: bool = False

        self._door_remaining_s: int = 0
        self._defrost_remaining_s: int = 0
        self._compressor_forced: Optional[bool] = None
        self._defrost_forced: Optional[bool] = None

        # Telemetry-layer spoofing state (never alters physical_temp_c)
        self._spoof_temp_c: Optional[float] = None
        self._spoof_offset_c: float = 0.0

    def set_setpoint(self, new_setpoint_c: float) -> None:
        self.setpoint_c = float(new_setpoint_c)

    def force_compressor(self, state: Optional[bool]) -> None:
        self._compressor_forced = state

    def force_defrost(self, state: Optional[bool]) -> None:
        self._defrost_forced = state

    def set_sensor_spoof(
        self,
        spoof_temp_c: Optional[float] = None,
        spoof_offset_c: float = 0.0,
    ) -> None:
        self._spoof_temp_c = spoof_temp_c
        self._spoof_offset_c = float(spoof_offset_c)

    def clear_sensor_spoof(self) -> None:
        self._spoof_temp_c = None
        self._spoof_offset_c = 0.0

    def _update_defrost(self) -> None:
        if self._defrost_forced is not None:
            self.defrost_on = self._defrost_forced
            return

        if self._defrost_remaining_s > 0:
            self._defrost_remaining_s -= 1
            self.defrost_on = True
            return

        if (
            self.tick > 0
            and self.config.defrost_interval_s > 0
            and self.tick % self.config.defrost_interval_s == 0
        ):
            self._defrost_remaining_s = max(0, self.config.defrost_duration_s - 1)
            self.defrost_on = True
        else:
            self.defrost_on = False

    def _update_door(self) -> None:
        if self._door_remaining_s > 0:
            self._door_remaining_s -= 1
            self.door_open = True
            return

        if float(self._rng.random()) < self.config.door_open_prob_per_s:
            self._door_remaining_s = max(0, self.config.door_open_duration_s - 1)
            self.door_open = True
        else:
            self.door_open = False

    def _update_compressor(self) -> None:
        if self._compressor_forced is not None:
            self.compressor_on = self._compressor_forced
            return

        if self.defrost_on:
            self.compressor_on = False
            return

        if self.physical_temp_c > self.setpoint_c + self.config.deadband_c:
            self.compressor_on = True
        elif self.physical_temp_c < self.setpoint_c - self.config.deadband_c:
            self.compressor_on = False

    def step(self, dt_seconds: float = 1.0, ambient_temp_c: float = 22.0) -> TelemetryRecord:
        """Advance physical simulation by one step and emit telemetry."""
        self.tick += 1
        self.seq += 1
        ts = self.start_ts + self.tick * dt_seconds

        self._update_defrost()
        self._update_door()
        self._update_compressor()

        # Discrete-time thermal energy balance on trusted physical temperature
        temp_diff = ambient_temp_c - self.physical_temp_c
        delta_t = self.config.ambient_heat_coeff * temp_diff * dt_seconds

        if self.door_open:
            delta_t += self.config.door_heat_coeff * temp_diff * dt_seconds

        if self.compressor_on and not self.defrost_on:
            delta_t -= self.config.cooling_rate_c_per_s * dt_seconds

        if self.defrost_on:
            delta_t += self.config.defrost_heat_c_per_s * dt_seconds

        self.physical_temp_c = round(self.physical_temp_c + delta_t, 4)

        if self.compressor_on and not self.defrost_on:
            power_kw = self.config.compressor_power_kw
        elif self.defrost_on:
            power_kw = 0.45
        else:
            power_kw = 0.15

        in_safe_range = self.config.safe_min_c <= self.physical_temp_c <= self.config.safe_max_c

        # Sensor reading is derived from physical state + noise, then optionally spoofed
        noise = float(self._rng.normal(0.0, self.config.sensor_noise_std_c))
        measured_temp_c = self.physical_temp_c + noise

        if self._spoof_temp_c is not None:
            reported_temp_c = round(float(self._spoof_temp_c), 4)
            is_spoofed = True
        elif self._spoof_offset_c != 0.0:
            reported_temp_c = round(measured_temp_c + self._spoof_offset_c, 4)
            is_spoofed = True
        else:
            reported_temp_c = round(measured_temp_c, 4)
            is_spoofed = False

        return TelemetryRecord(
            ts=ts,
            tick=self.tick,
            zone_id=self.config.zone_id,
            seq=self.seq,
            reported_temp_c=reported_temp_c,
            physical_temp_c=self.physical_temp_c,
            setpoint_c=self.setpoint_c,
            compressor_on=self.compressor_on,
            defrost_on=self.defrost_on,
            door_open=self.door_open,
            power_kw=round(power_kw, 3),
            in_safe_range=in_safe_range,
            is_spoofed=is_spoofed,
        )


def load_simulation_config(config_path: Path | str = "configs/scenarios.yaml") -> Dict[str, Any]:
    """Load YAML simulation and scenario configuration."""
    path = Path(config_path)
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


class RefrigerationPlantSimulator:
    """Multi-zone supermarket refrigeration plant simulator."""

    def __init__(
        self,
        zone_configs: Dict[str, ZoneConfig],
        seed: int = 42,
        dt_seconds: float = 1.0,
        ambient_temp_c: float = 22.0,
        start_ts: float = 0.0,
    ) -> None:
        self.seed = seed
        self.dt_seconds = dt_seconds
        self.ambient_temp_c = ambient_temp_c
        self.zones: Dict[str, ZoneSimulator] = {}

        for idx, (zone_id, cfg) in enumerate(zone_configs.items()):
            zone_seed = seed * 1009 + idx * 37
            self.zones[zone_id] = ZoneSimulator(cfg, seed=zone_seed, start_ts=start_ts)

    @classmethod
    def from_yaml(
        cls,
        config_path: Path | str = "configs/scenarios.yaml",
        seed: Optional[int] = None,
        start_ts: float = 0.0,
    ) -> "RefrigerationPlantSimulator":
        raw = load_simulation_config(config_path)
        sim_cfg = raw["simulation"]
        zone_configs: Dict[str, ZoneConfig] = {}
        for zone_id, zdata in raw["zones"].items():
            zone_configs[zone_id] = ZoneConfig(zone_id=zone_id, **zdata)

        chosen_seed = int(seed if seed is not None else sim_cfg["seeds"][0])
        return cls(
            zone_configs=zone_configs,
            seed=chosen_seed,
            dt_seconds=float(sim_cfg["dt_seconds"]),
            ambient_temp_c=float(sim_cfg["ambient_temp_c"]),
            start_ts=start_ts,
        )

    def apply_command(self, zone_id: str, cmd_type: str, value: Any) -> None:
        if zone_id not in self.zones:
            raise KeyError(f"Unknown zone_id: {zone_id}")
        zone = self.zones[zone_id]

        if cmd_type == "SET_SETPOINT":
            zone.set_setpoint(float(value))
        elif cmd_type == "SET_COMPRESSOR":
            zone.force_compressor(None if value is None else bool(value))
        elif cmd_type == "TRIGGER_DEFROST":
            zone.force_defrost(None if value is None else bool(value))
        else:
            raise ValueError(f"Unsupported command type: {cmd_type}")

    def set_sensor_spoof(
        self,
        zone_id: str,
        spoof_temp_c: Optional[float] = None,
        spoof_offset_c: float = 0.0,
    ) -> None:
        if zone_id not in self.zones:
            raise KeyError(f"Unknown zone_id: {zone_id}")
        self.zones[zone_id].set_sensor_spoof(spoof_temp_c=spoof_temp_c, spoof_offset_c=spoof_offset_c)

    def clear_sensor_spoof(self, zone_id: str) -> None:
        if zone_id not in self.zones:
            raise KeyError(f"Unknown zone_id: {zone_id}")
        self.zones[zone_id].clear_sensor_spoof()

    def step(self) -> List[TelemetryRecord]:
        return [
            zone.step(dt_seconds=self.dt_seconds, ambient_temp_c=self.ambient_temp_c)
            for zone in self.zones.values()
        ]

    def run(self, duration_seconds: int) -> pd.DataFrame:
        records: List[Dict[str, Any]] = []
        for _ in range(duration_seconds):
            for rec in self.step():
                records.append(rec.to_dict())
        return pd.DataFrame(records)
