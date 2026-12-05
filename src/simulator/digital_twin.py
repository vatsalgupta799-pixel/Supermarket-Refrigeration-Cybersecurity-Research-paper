"""Extended Digital Twin simulator supporting diurnal ambient curves and F1-F4 faults.

Preserves original Phase 1 RefrigerationPlantSimulator behaviour when diurnal_amp_c=0
and no faults are active.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.simulator.refrigeration import (
    RefrigerationPlantSimulator,
    TelemetryRecord,
    ZoneConfig,
    ZoneSimulator,
    load_simulation_config,
)


class DigitalTwinZoneSimulator(ZoneSimulator):
    """Extends ZoneSimulator with fault injection (F1-F4) and gradual sensor drift (A6)."""

    def __init__(self, config: ZoneConfig, seed: int = 42, start_ts: float = 0.0) -> None:
        super().__init__(config=config, seed=seed, start_ts=start_ts)
        self._cooling_factor: float = 1.0
        self._noise_multiplier: float = 1.0
        self._door_prob_multiplier: float = 1.0
        self._drift_offset_c: float = 0.0
        self._drift_rate_c_per_s: float = 0.0
        self._last_measured_temp_c: float = config.initial_temp_c

    def _update_compressor(self) -> None:
        if self._compressor_forced is not None:
            self.compressor_on = self._compressor_forced
            return
        if self.defrost_on:
            self.compressor_on = False
            return
        # Closed-loop control uses sensor measurement (subject to noise/drift/spoof)
        # while physical_temp_c remains the independent physical ground truth.
        if self._last_measured_temp_c > self.setpoint_c + self.config.deadband_c:
            self.compressor_on = True
        elif self._last_measured_temp_c < self.setpoint_c - self.config.deadband_c:
            self.compressor_on = False

    def set_fault_modifiers(
        self,
        cooling_factor: float = 1.0,
        noise_multiplier: float = 1.0,
        door_prob_multiplier: float = 1.0,
    ) -> None:
        self._cooling_factor = float(cooling_factor)
        self._noise_multiplier = float(noise_multiplier)
        self._door_prob_multiplier = float(door_prob_multiplier)

    def set_sensor_drift(self, drift_rate_c_per_s: float) -> None:
        self._drift_rate_c_per_s = float(drift_rate_c_per_s)

    def clear_sensor_drift(self) -> None:
        self._drift_rate_c_per_s = 0.0
        self._drift_offset_c = 0.0

    def step(self, dt_seconds: float = 1.0, ambient_temp_c: float = 22.0) -> TelemetryRecord:
        self.tick += 1
        self.seq += 1
        ts = self.start_ts + self.tick * dt_seconds

        self._update_defrost()

        # Door-open with optional fault multiplier
        if self._door_remaining_s > 0:
            self._door_remaining_s -= 1
            self.door_open = True
        else:
            eff_prob = min(1.0, self.config.door_open_prob_per_s * self._door_prob_multiplier)
            if float(self._rng.random()) < eff_prob:
                self._door_remaining_s = max(0, self.config.door_open_duration_s - 1)
                self.door_open = True
            else:
                self.door_open = False

        self._update_compressor()

        temp_diff = ambient_temp_c - self.physical_temp_c
        delta_t = self.config.ambient_heat_coeff * temp_diff * dt_seconds
        if self.door_open:
            delta_t += self.config.door_heat_coeff * temp_diff * dt_seconds
        if self.compressor_on and not self.defrost_on:
            delta_t -= (self.config.cooling_rate_c_per_s * self._cooling_factor) * dt_seconds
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

        # Sensor reading (never alters physical_temp_c)
        noise_std = self.config.sensor_noise_std_c * self._noise_multiplier
        noise = float(self._rng.normal(0.0, noise_std))

        if self._drift_rate_c_per_s != 0.0:
            self._drift_offset_c += self._drift_rate_c_per_s * dt_seconds

        measured = self.physical_temp_c + noise
        if self._spoof_temp_c is not None:
            reported_temp_c = round(float(self._spoof_temp_c), 4)
            is_spoofed = True
        elif self._spoof_offset_c != 0.0 or self._drift_offset_c != 0.0:
            reported_temp_c = round(measured + self._spoof_offset_c + self._drift_offset_c, 4)
            is_spoofed = True
        else:
            reported_temp_c = round(measured, 4)
            is_spoofed = False

        self._last_measured_temp_c = reported_temp_c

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


class DigitalTwinPlantSimulator(RefrigerationPlantSimulator):
    """Multi-zone Digital Twin supporting diurnal ambient temperatures and F1-F4 faults."""

    def __init__(
        self,
        zone_configs: Dict[str, ZoneConfig],
        seed: int = 42,
        dt_seconds: float = 1.0,
        ambient_temp_c: float = 22.0,
        diurnal_amp_c: float = 0.0,
        diurnal_period_s: float = 600.0,
        start_ts: float = 0.0,
    ) -> None:
        self.seed = seed
        self.dt_seconds = dt_seconds
        self.ambient_temp_c = ambient_temp_c
        self.diurnal_amp_c = diurnal_amp_c
        self.diurnal_period_s = diurnal_period_s
        self._tick_counter = 0
        self._ambient_delta_c = 0.0
        self.zones: Dict[str, ZoneSimulator] = {}

        for idx, (zone_id, cfg) in enumerate(zone_configs.items()):
            zone_seed = seed * 1009 + idx * 37
            self.zones[zone_id] = DigitalTwinZoneSimulator(cfg, seed=zone_seed, start_ts=start_ts)

    @classmethod
    def from_yaml(
        cls,
        config_path: Path | str = "configs/scenarios_v2.yaml",
        seed: Optional[int] = None,
        start_ts: float = 0.0,
    ) -> "DigitalTwinPlantSimulator":
        raw = load_simulation_config(config_path)
        sim_cfg = raw["simulation"]
        zone_configs = {zid: ZoneConfig(zone_id=zid, **zdata) for zid, zdata in raw["zones"].items()}
        chosen_seed = int(seed if seed is not None else sim_cfg.get("train_seed", 42))
        return cls(
            zone_configs=zone_configs,
            seed=chosen_seed,
            dt_seconds=float(sim_cfg["dt_seconds"]),
            ambient_temp_c=float(sim_cfg["ambient_temp_c"]),
            diurnal_amp_c=float(sim_cfg.get("diurnal_amp_c", 0.0)),
            diurnal_period_s=float(sim_cfg.get("diurnal_period_s", 600.0)),
            start_ts=start_ts,
        )

    def current_ambient_temp_c(self) -> float:
        diurnal = (
            self.diurnal_amp_c * math.sin(2.0 * math.pi * self._tick_counter / self.diurnal_period_s)
            if self.diurnal_amp_c > 0.0
            else 0.0
        )
        return self.ambient_temp_c + diurnal + self._ambient_delta_c

    def apply_faults_for_tick(self, tick: int, faults: List[Dict[str, Any]]) -> None:
        # Reset defaults each tick, then apply active faults
        self._ambient_delta_c = 0.0
        for z in self.zones.values():
            assert isinstance(z, DigitalTwinZoneSimulator)
            z.set_fault_modifiers(1.0, 1.0, 1.0)
            if z._defrost_forced is True and not any(
                f["fault_id"] == "F3" and int(f["start_tick"]) <= tick <= int(f["end_tick"]) for f in faults
            ):
                z.force_defrost(None)

        for flt in faults:
            if not (int(flt["start_tick"]) <= tick <= int(flt["end_tick"])):
                continue
            fid = flt["fault_id"]
            z = self.zones[flt["target_zone"]]
            assert isinstance(z, DigitalTwinZoneSimulator)
            if fid == "F1":
                z.set_fault_modifiers(cooling_factor=float(flt.get("cooling_factor", 0.6)))
            elif fid == "F2":
                z.set_fault_modifiers(noise_multiplier=float(flt.get("noise_multiplier", 5.0)))
            elif fid == "F3":
                z.force_defrost(True)
            elif fid == "F4":
                self._ambient_delta_c = float(flt.get("ambient_delta_c", 4.0))
                z.set_fault_modifiers(door_prob_multiplier=float(flt.get("door_prob_multiplier", 2.0)))

    def step(self) -> List[TelemetryRecord]:
        self._tick_counter += 1
        amb = self.current_ambient_temp_c()
        return [zone.step(dt_seconds=self.dt_seconds, ambient_temp_c=amb) for zone in self.zones.values()]
