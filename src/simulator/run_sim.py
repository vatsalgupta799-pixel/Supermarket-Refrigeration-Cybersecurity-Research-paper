"""CLI entrypoint to run the refrigeration simulator in normal mode."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.simulator.refrigeration import RefrigerationPlantSimulator


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the deterministic supermarket refrigeration process simulator."
    )
    parser.add_argument(
        "--config",
        type=str,
        default="configs/scenarios.yaml",
        help="Path to YAML configuration file.",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=600,
        help="Simulation duration in seconds (ticks).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic random seed.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="results/sample_normal_telemetry.csv",
        help="Output CSV file path.",
    )
    args = parser.parse_args()

    plant = RefrigerationPlantSimulator.from_yaml(config_path=args.config, seed=args.seed)
    df = plant.run(duration_seconds=args.duration)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)

    print(
        f"Simulation complete: rows={len(df)}, zones={df['zone_id'].nunique()}, "
        f"seed={args.seed}, output={out_path}"
    )


if __name__ == "__main__":
    main()
