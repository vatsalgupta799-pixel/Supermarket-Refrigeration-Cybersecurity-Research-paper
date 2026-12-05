"""Unit tests for the supermarket refrigeration process simulator."""

from __future__ import annotations

import pandas as pd

from src.simulator.refrigeration import RefrigerationPlantSimulator


def test_three_zones_loaded_and_normal_operating_limits() -> None:
    """Normal 600s run simulates all three zones within safe operating bounds."""
    plant = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    df = plant.run(duration_seconds=600)

    assert set(df["zone_id"].unique()) == {"chilled_dairy", "frozen_meat", "fresh_produce"}
    assert len(df) == 600 * 3
    assert df["in_safe_range"].all(), "Normal operation breached safe temperature bounds"
    assert (~df["is_spoofed"]).all(), "Normal operation must not be marked spoofed"


def test_reproducibility_same_seed_and_different_seed() -> None:
    """Identical seeds yield identical trajectories; different seeds diverge."""
    plant_a = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    plant_b = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    plant_c = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=101)

    df_a = plant_a.run(duration_seconds=120)
    df_b = plant_b.run(duration_seconds=120)
    df_c = plant_c.run(duration_seconds=120)

    pd.testing.assert_frame_equal(df_a, df_b)
    assert not df_a["reported_temp_c"].equals(df_c["reported_temp_c"])


def test_thermal_cooling_and_warming_behaviour() -> None:
    """Compressor ON cools the zone; compressor forced OFF allows warming."""
    plant = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    zone = plant.zones["frozen_meat"]

    # Force compressor ON and verify cooling
    start_temp = zone.physical_temp_c
    plant.apply_command("frozen_meat", "SET_COMPRESSOR", True)
    for _ in range(30):
        zone.step(dt_seconds=1.0, ambient_temp_c=22.0)
    assert zone.physical_temp_c < start_temp

    # Force compressor OFF and verify warming
    cool_temp = zone.physical_temp_c
    plant.apply_command("frozen_meat", "SET_COMPRESSOR", False)
    for _ in range(60):
        zone.step(dt_seconds=1.0, ambient_temp_c=22.0)
    assert zone.physical_temp_c > cool_temp


def test_operating_limit_breach_when_compressor_disabled() -> None:
    """Disabling compressor causes physical temperature to breach safe_max_c."""
    plant = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    plant.apply_command("frozen_meat", "SET_COMPRESSOR", False)

    records = [plant.zones["frozen_meat"].step(dt_seconds=1.0, ambient_temp_c=22.0) for _ in range(120)]
    assert records[-1].physical_temp_c > plant.zones["frozen_meat"].config.safe_max_c
    assert records[-1].in_safe_range is False


def test_sensor_spoofing_preserves_physical_ground_truth() -> None:
    """Sensor spoofing alters reported_temp_c without modifying physical_temp_c."""
    plant = RefrigerationPlantSimulator.from_yaml("configs/scenarios.yaml", seed=42)
    plant.apply_command("frozen_meat", "SET_COMPRESSOR", False)
    plant.set_sensor_spoof("frozen_meat", spoof_temp_c=-18.0)

    records = [plant.zones["frozen_meat"].step(dt_seconds=1.0, ambient_temp_c=22.0) for _ in range(100)]

    assert all(r.reported_temp_c == -18.0 for r in records)
    assert all(r.is_spoofed is True for r in records)
    assert records[-1].physical_temp_c > -15.0
    assert records[-1].in_safe_range is False
