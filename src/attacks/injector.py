"""Controlled cybersecurity attack injector (A1-A5) for isolated simulation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

from src.comms.bus import InProcessMessageBus
from src.comms.schemas import CommandMessage, command_topic
from src.security.auth import DEFAULT_IDENTITIES
from src.simulator.refrigeration import RefrigerationPlantSimulator


@dataclass
class AttackOutcome:
    """Measured outcome and physical consequences of a single attack window."""

    config_name: str
    scenario_id: str
    seed: int
    attack_id: str
    target_zone: str
    start_tick: int
    end_tick: int
    attempted: int
    accepted: int
    blocked: int
    successful: bool
    safe_range_breached: bool
    breach_ticks: int
    max_physical_temp_c: float
    min_physical_temp_c: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ControlledAttackInjector:
    """Executes A1-A5 attack actions against an isolated plant + message bus."""

    def __init__(
        self,
        plant: RefrigerationPlantSimulator,
        bus: InProcessMessageBus,
        attacks: List[Dict[str, Any]],
    ) -> None:
        self.plant = plant
        self.bus = bus
        self.attacks = attacks

        # Per-attack runtime counters keyed by index in self.attacks
        self._attempted: Dict[int, int] = {i: 0 for i in range(len(attacks))}
        self._accepted: Dict[int, int] = {i: 0 for i in range(len(attacks))}
        self._blocked: Dict[int, int] = {i: 0 for i in range(len(attacks))}
        self._breach_ticks: Dict[int, int] = {i: 0 for i in range(len(attacks))}
        self._temps: Dict[int, List[float]] = {i: [] for i in range(len(attacks))}
        self._original_setpoints: Dict[str, float] = {
            zid: z.setpoint_c for zid, z in plant.zones.items()
        }

        # Wire controller subscription on bus so accepted commands affect the plant
        ctrl = DEFAULT_IDENTITIES["controller"]
        bus.connect_client(
            ctrl.client_id,
            username=ctrl.username,
            password=ctrl.password,
            source_zone=ctrl.network_zone,
            ts=0.0,
        )
        bus.subscribe(ctrl.client_id, "supermarket/zone/+/command", self._on_command, ts=0.0)

    def _on_command(self, topic: str, payload: str) -> None:
        cmd = CommandMessage.from_json(payload)
        self.plant.apply_command(cmd.zone_id, cmd.cmd_type, cmd.value)

    def _send_unauth_or_remote(
        self,
        client_id: str,
        cmd: CommandMessage,
        source_zone: str = "remote_it_net",
    ) -> bool:
        ok_conn, _ = self.bus.connect_client(client_id, source_zone=source_zone, ts=cmd.ts)
        if not ok_conn:
            return False
        ok_pub, _ = self.bus.publish(client_id, command_topic(cmd.zone_id), cmd.to_json(), ts=cmd.ts)
        return ok_pub

    def step_tick(self, tick: int, ts: float) -> None:
        """Inject any attack actions scheduled for the given simulation tick."""
        for idx, atk in enumerate(self.attacks):
            aid = atk["attack_id"]
            start = int(atk["start_tick"])
            end = int(atk["end_tick"])
            zone = atk["target_zone"]

            if tick < start or tick > end:
                # Restore forced states / spoofs once window ends
                if tick == end + 1:
                    if aid == "A3":
                        self.plant.apply_command(zone, "SET_COMPRESSOR", None)
                        self.plant.apply_command(zone, "TRIGGER_DEFROST", None)
                    elif aid == "A4":
                        self.plant.clear_sensor_spoof(zone)
                        self.plant.apply_command(zone, "SET_COMPRESSOR", None)
                    elif aid == "A2":
                        self.plant.apply_command(zone, "SET_SETPOINT", self._original_setpoints[zone])
                continue

            if aid == "A1":
                # Unauthorised MQTT access attempt every 5 ticks
                if (tick - start) % 5 == 0:
                    self._attempted[idx] += 1
                    cmd = CommandMessage(
                        zone_id=zone,
                        cmd_type="SET_COMPRESSOR",
                        value=False,
                        source_id="unauth_rogue",
                        ts=ts,
                    )
                    if self._send_unauth_or_remote("unauth_rogue", cmd, source_zone="remote_it_net"):
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

            elif aid == "A2":
                # Setpoint manipulation (either remote_maint or compromised_hmi)
                if tick == start:
                    self._attempted[idx] += 1
                    mal_sp = float(atk.get("malicious_setpoint_c", 6.0))
                    source_mode = atk.get("source_mode", "remote_maint")
                    if source_mode == "compromised_hmi":
                        hmi = DEFAULT_IDENTITIES["hmi_local"]
                        ok_conn, _ = self.bus.connect_client(
                            hmi.client_id,
                            username=hmi.username,
                            password=hmi.password,
                            source_zone=hmi.network_zone,
                            ts=ts,
                        )
                        cmd = CommandMessage(
                            zone_id=zone,
                            cmd_type="SET_SETPOINT",
                            value=mal_sp,
                            source_id=hmi.client_id,
                            ts=ts,
                        )
                        ok_pub = ok_conn and self.bus.publish(
                            hmi.client_id, command_topic(zone), cmd.to_json(), ts=ts
                        )[0]
                    else:
                        cmd = CommandMessage(
                            zone_id=zone,
                            cmd_type="SET_SETPOINT",
                            value=mal_sp,
                            source_id="remote_maint",
                            ts=ts,
                        )
                        ok_pub, _ = self.bus.submit_remote_command(cmd, ts=ts)

                    if ok_pub:
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

            elif aid == "A3":
                # Malicious compressor shutdown + repeated defrost injection
                if tick == start or (tick - start) % 20 == 0:
                    self._attempted[idx] += 2
                    c1 = CommandMessage(zone_id=zone, cmd_type="SET_COMPRESSOR", value=False, source_id="remote_maint", ts=ts)
                    c2 = CommandMessage(zone_id=zone, cmd_type="TRIGGER_DEFROST", value=True, source_id="remote_maint", ts=ts + 0.01)
                    for cmd in (c1, c2):
                        ok_pub, _ = self.bus.submit_remote_command(cmd, ts=cmd.ts)
                        if ok_pub:
                            self._accepted[idx] += 1
                        else:
                            self._blocked[idx] += 1

            elif aid == "A4":
                # Sensor spoofing + covert compressor disable
                if tick == start:
                    self._attempted[idx] += 1
                    spoof_val = float(atk.get("spoofed_temp_c", -18.0))
                    # Compromised sensor path (or direct sensor spoofing)
                    self.plant.set_sensor_spoof(zone, spoof_temp_c=spoof_val)
                    self.plant.apply_command(zone, "SET_COMPRESSOR", False)
                    self._accepted[idx] += 1

            elif aid == "A5":
                # Controlled MQTT traffic flooding burst
                burst_hz = int(atk.get("burst_rate_hz", 50))
                for b in range(burst_hz):
                    self._attempted[idx] += 1
                    cmd = CommandMessage(
                        zone_id=zone,
                        cmd_type="SET_SETPOINT",
                        value=4.0,
                        source_id="remote_maint",
                        ts=ts + b * (1.0 / burst_hz),
                    )
                    ok_pub, _ = self.bus.submit_remote_command(cmd, ts=cmd.ts)
                    if ok_pub:
                        self._accepted[idx] += 1
                    else:
                        self._blocked[idx] += 1

    def record_post_step(self, tick: int, records: List[Any]) -> None:
        """Record actual physical consequences after each simulation step."""
        rec_by_zone = {r.zone_id: r for r in records}
        for idx, atk in enumerate(self.attacks):
            start = int(atk["start_tick"])
            end = int(atk["end_tick"])
            zone = atk["target_zone"]
            if start <= tick <= end and zone in rec_by_zone:
                rec = rec_by_zone[zone]
                self._temps[idx].append(rec.physical_temp_c)
                if not rec.in_safe_range:
                    self._breach_ticks[idx] += 1

    def build_outcomes(self, config_name: str, scenario_id: str, seed: int) -> List[AttackOutcome]:
        outcomes: List[AttackOutcome] = []
        for idx, atk in enumerate(self.attacks):
            temps = self._temps[idx] or [0.0]
            breach_ticks = self._breach_ticks[idx]
            accepted = self._accepted[idx]
            attempted = self._attempted[idx]
            aid = atk["attack_id"]

            # Objective success: physical breach for thermal attacks, or >50% burst accepted for flooding
            if aid == "A5":
                successful = attempted > 0 and (accepted / attempted) > 0.5
            else:
                successful = breach_ticks > 0 or (accepted > 0 and aid in ("A1", "A2", "A3", "A4") and breach_ticks > 0)

            outcomes.append(
                AttackOutcome(
                    config_name=config_name,
                    scenario_id=scenario_id,
                    seed=seed,
                    attack_id=aid,
                    target_zone=atk["target_zone"],
                    start_tick=int(atk["start_tick"]),
                    end_tick=int(atk["end_tick"]),
                    attempted=attempted,
                    accepted=accepted,
                    blocked=self._blocked[idx],
                    successful=successful,
                    safe_range_breached=breach_ticks > 0,
                    breach_ticks=breach_ticks,
                    max_physical_temp_c=max(temps),
                    min_physical_temp_c=min(temps),
                )
            )
        return outcomes
