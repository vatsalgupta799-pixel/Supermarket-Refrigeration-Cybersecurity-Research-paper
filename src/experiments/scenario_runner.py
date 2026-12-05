"""Controlled scenario runner comparing Baseline, Configuration A, and Configuration B."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.attacks.injector import AttackOutcome, ControlledAttackInjector
from src.comms.bus import InProcessMessageBus
from src.comms.schemas import telemetry_topic
from src.security.auth import DEFAULT_IDENTITIES
from src.security.gateway import RestrictedRemoteGateway
from src.simulator.refrigeration import RefrigerationPlantSimulator, load_simulation_config


@dataclass(frozen=True)
class SecurityConfigProfile:
    """Defines preventive and detective settings for an experimental configuration."""

    name: str
    enforce_auth: bool
    segmented: bool
    anomaly_detection_enabled: bool


CONFIG_PROFILES: Dict[str, SecurityConfigProfile] = {
    "Baseline": SecurityConfigProfile(
        name="Baseline",
        enforce_auth=False,
        segmented=False,
        anomaly_detection_enabled=False,
    ),
    "Config_A": SecurityConfigProfile(
        name="Config_A",
        enforce_auth=True,
        segmented=True,
        anomaly_detection_enabled=False,
    ),
    "Config_B": SecurityConfigProfile(
        name="Config_B",
        enforce_auth=True,
        segmented=True,
        anomaly_detection_enabled=True,
    ),
}


def run_single_scenario(
    config_profile: SecurityConfigProfile,
    scenario_id: str,
    seed: int,
    config_path: Path | str = "configs/scenarios.yaml",
) -> Tuple[pd.DataFrame, pd.DataFrame, List[AttackOutcome]]:
    """Execute one (configuration, scenario, seed) simulation run."""
    raw = load_simulation_config(config_path)
    duration = int(raw["simulation"]["duration_seconds"])
    scenario_cfg = raw["scenarios"][scenario_id]
    attacks = list(scenario_cfg.get("attacks", []))

    plant = RefrigerationPlantSimulator.from_yaml(config_path=config_path, seed=seed, start_ts=0.0)
    bus = InProcessMessageBus(
        enforce_auth=config_profile.enforce_auth,
        segmented=config_profile.segmented,
        gateway=RestrictedRemoteGateway(),
    )

    # Connect zone sensors so normal telemetry flows over the bus
    for zone_id in plant.zones:
        ident = DEFAULT_IDENTITIES[f"sensor_{zone_id}"]
        bus.connect_client(
            ident.client_id,
            username=ident.username,
            password=ident.password,
            source_zone=ident.network_zone,
            ts=0.0,
        )

    injector = ControlledAttackInjector(plant=plant, bus=bus, attacks=attacks)

    telemetry_rows: List[Dict[str, Any]] = []
    for tick in range(1, duration + 1):
        ts = float(tick)
        injector.step_tick(tick=tick, ts=ts)
        records = plant.step()
        injector.record_post_step(tick=tick, records=records)

        for rec in records:
            row = rec.to_dict()
            row["config_name"] = config_profile.name
            row["scenario_id"] = scenario_id
            row["seed"] = seed
            telemetry_rows.append(row)

            sensor_id = f"sensor_{rec.zone_id}"
            bus.publish(
                sensor_id,
                telemetry_topic(rec.zone_id),
                f'{{"temp_c": {rec.reported_temp_c}, "seq": {rec.seq}}}',
                ts=ts,
            )

    net_rows = [
        {
            **ev.to_dict(),
            "config_name": config_profile.name,
            "scenario_id": scenario_id,
            "seed": seed,
        }
        for ev in bus.events
    ]
    outcomes = injector.build_outcomes(
        config_name=config_profile.name,
        scenario_id=scenario_id,
        seed=seed,
    )
    return pd.DataFrame(telemetry_rows), pd.DataFrame(net_rows), outcomes


def run_phase3_suite(
    config_path: Path | str = "configs/scenarios.yaml",
    output_dir: Path | str = "results/phase3",
    seeds: Optional[List[int]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run all scenarios across Baseline, Config_A, and Config_B with identical seeds."""
    raw = load_simulation_config(config_path)
    chosen_seeds = seeds if seeds is not None else [int(s) for s in raw["simulation"]["seeds"]]
    scenario_ids = list(raw["scenarios"].keys())

    all_tel: List[pd.DataFrame] = []
    all_net: List[pd.DataFrame] = []
    all_gt: List[Dict[str, Any]] = []

    for cfg_name, profile in CONFIG_PROFILES.items():
        for sc_id in scenario_ids:
            for seed in chosen_seeds:
                tel_df, net_df, outcomes = run_single_scenario(
                    config_profile=profile,
                    scenario_id=sc_id,
                    seed=seed,
                    config_path=config_path,
                )
                all_tel.append(tel_df)
                all_net.append(net_df)
                all_gt.extend(o.to_dict() for o in outcomes)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    tel_all = pd.concat(all_tel, ignore_index=True)
    net_all = pd.concat(all_net, ignore_index=True)
    gt_all = pd.DataFrame(all_gt)

    tel_all.to_csv(out_path / "telemetry.csv", index=False)
    net_all.to_csv(out_path / "network_events.csv", index=False)
    gt_all.to_csv(out_path / "ground_truth.csv", index=False)

    return tel_all, net_all, gt_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 3 controlled attack simulation suite.")
    parser.add_argument("--config", type=str, default="configs/scenarios.yaml")
    parser.add_argument("--output-dir", type=str, default="results/phase3")
    args = parser.parse_args()

    tel_df, net_df, gt_df = run_phase3_suite(config_path=args.config, output_dir=args.output_dir)
    print(
        f"Phase 3 suite complete: telemetry_rows={len(tel_df)}, "
        f"network_events={len(net_df)}, ground_truth_rows={len(gt_df)}"
    )
    print(
        gt_df.groupby(["config_name", "scenario_id", "attack_id"])[
            ["attempted", "accepted", "blocked", "successful", "safe_range_breached"]
        ].sum(numeric_only=True)
    )


if __name__ == "__main__":
    main()
