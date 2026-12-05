"""Extended controlled attack injector supporting A1-A10 for Phase 8."""

from __future__ import annotations

from typing import Any, Dict, List

from src.attacks.injector import AttackOutcome, ControlledAttackInjector
from src.comms.bus import InProcessMessageBus
from src.comms.schemas import CommandMessage, command_topic
from src.security.auth import DEFAULT_IDENTITIES
from src.simulator.digital_twin import DigitalTwinPlantSimulator, DigitalTwinZoneSimulator


class ExtendedAttackInjector(ControlledAttackInjector):
    """Supports Phase 3 attacks (A1-A5) and Phase 8 stealthy/evasive attacks (A6-A10)."""

    def __init__(
        self,
        plant: DigitalTwinPlantSimulator,
        bus: InProcessMessageBus,
        attacks: List[Dict[str, Any]],
    ) -> None:
        super().__init__(plant=plant, bus=bus, attacks=attacks)

    def step_tick(self, tick: int, ts: float) -> None:
        # Handle A1-A5 via base class, plus A2_HMI and A6-A10
        for idx, atk in enumerate(self.attacks):
            aid = atk["attack_id"]
            start = int(atk["start_tick"])
            end = int(atk["end_tick"])
            zone = atk["target_zone"]

            if aid in ("A1", "A2", "A3", "A4", "A5"):
                # Delegate single-attack slice to parent logic
                continue

            if tick < start or tick > end:
                if tick == end + 1:
                    if aid == "A6":
                        z = self.plant.zones[zone]
                        if isinstance(z, DigitalTwinZoneSimulator):
                            z.clear_sensor_drift()
                    elif aid in ("A2_HMI", "A7", "A8", "A9"):
                        self.plant.apply_command(zone, "SET_SETPOINT", self._original_setpoints[zone])
                    elif aid == "A10":
                        self.plant.apply_command(zone, "SET_COMPRESSOR", None)
                continue

            if aid == "A2_HMI":
                if tick == start:
                    self._attempted[idx] += 1
                    hmi = DEFAULT_IDENTITIES["hmi_local"]
                    ok_conn, _ = self.bus.connect_client(
                        hmi.client_id, hmi.username, hmi.password, source_zone=hmi.network_zone, ts=ts
                    )
                    cmd = CommandMessage(
                        zone_id=zone,
                        cmd_type="SET_SETPOINT",
                        value=float(atk.get("malicious_setpoint_c", 6.0)),
                        source_id=hmi.client_id,
                        ts=ts,
                    )
                    ok_pub = ok_conn and self.bus.publish(hmi.client_id, command_topic(zone), cmd.to_json(), ts=ts)[0]
                    if ok_pub:
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

            elif aid == "A6":
                # Gradual sensor drift: activates drift rate over [start, end]
                if tick == start:
                    self._attempted[idx] += 1
                    z = self.plant.zones[zone]
                    if isinstance(z, DigitalTwinZoneSimulator):
                        z.set_sensor_drift(float(atk.get("drift_rate_c_per_s", -0.025)))
                    self._accepted[idx] += 1

            elif aid == "A7":
                # Intermittent setpoint pulses via compromised hmi_local
                period = int(atk.get("pulse_period_s", 60))
                on_s = int(atk.get("pulse_on_s", 20))
                phase = (tick - start) % period
                if phase == 0 or phase == on_s:
                    val = float(atk.get("malicious_setpoint_c", 4.0)) if phase == 0 else self._original_setpoints[zone]
                    self._attempted[idx] += 1
                    hmi = DEFAULT_IDENTITIES["hmi_local"]
                    ok_conn, _ = self.bus.connect_client(
                        hmi.client_id, hmi.username, hmi.password, source_zone=hmi.network_zone, ts=ts
                    )
                    cmd = CommandMessage(zone_id=zone, cmd_type="SET_SETPOINT", value=val, source_id=hmi.client_id, ts=ts)
                    ok_pub = ok_conn and self.bus.publish(hmi.client_id, command_topic(zone), cmd.to_json(), ts=ts)[0]
                    if ok_pub:
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

            elif aid == "A8":
                # Compromised remote_maint sending in-bounds setpoints just under rate limit (4 req / 5s)
                if (tick - start) % 5 == 0:
                    for b in range(4):
                        self._attempted[idx] += 1
                        cmd = CommandMessage(
                            zone_id=zone,
                            cmd_type="SET_SETPOINT",
                            value=float(atk.get("malicious_setpoint_c", -15.1)),
                            source_id="remote_maint",
                            ts=ts + b * 0.2,
                        )
                        ok_pub, _ = self.bus.submit_remote_command(cmd, ts=cmd.ts)
                        if ok_pub:
                            self._accepted[idx] += 1
                        else:
                            self._blocked[idx] += 1

            elif aid == "A9":
                # Combined: A2 HMI tamper on frozen_meat + A5 flood on fresh_produce
                if tick == start:
                    self._attempted[idx] += 1
                    hmi = DEFAULT_IDENTITIES["hmi_local"]
                    ok_conn, _ = self.bus.connect_client(
                        hmi.client_id, hmi.username, hmi.password, source_zone=hmi.network_zone, ts=ts
                    )
                    cmd = CommandMessage(
                        zone_id=zone,
                        cmd_type="SET_SETPOINT",
                        value=float(atk.get("malicious_setpoint_c", 6.0)),
                        source_id=hmi.client_id,
                        ts=ts,
                    )
                    ok_pub = ok_conn and self.bus.publish(hmi.client_id, command_topic(zone), cmd.to_json(), ts=ts)[0]
                    if ok_pub:
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1
                flood_zone = str(atk.get("flood_zone", "fresh_produce"))
                burst_hz = int(atk.get("burst_rate_hz", 40))
                if tick <= start + 30:
                    for b in range(burst_hz):
                        self._attempted[idx] += 1
                        fcmd = CommandMessage(
                            zone_id=flood_zone,
                            cmd_type="SET_SETPOINT",
                            value=4.0,
                            source_id="remote_maint",
                            ts=ts + b * (1.0 / burst_hz),
                        )
                        ok_f, _ = self.bus.submit_remote_command(fcmd, ts=fcmd.ts)
                        if ok_f:
                            self._accepted[idx] += 1
                        else:
                            self._blocked[idx] += 1

            elif aid == "A10":
                # Low-rate evasion probe every 15 ticks
                interval = int(atk.get("interval_ticks", 15))
                if (tick - start) % interval == 0:
                    self._attempted[idx] += 1
                    cmd = CommandMessage(
                        zone_id=zone,
                        cmd_type="SET_COMPRESSOR",
                        value=False,
                        source_id="unauth_lowrate",
                        ts=ts,
                    )
                    if self._send_unauth_or_remote("unauth_lowrate", cmd, source_zone="remote_it_net"):
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

        # Also run base class for any A1-A5 entries
        base_attacks = [a for a in self.attacks if a["attack_id"] in ("A1", "A2", "A3", "A4", "A5")]
        if base_attacks:
            super().step_tick(tick=tick, ts=ts)
