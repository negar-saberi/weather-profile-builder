#!/usr/bin/env python3
"""
Generic Weather Profile Builder

Converts daily weather data into an hourly profile using transparent,
configurable, general-purpose methods.

Input CSV columns:
    date, temperature_mean_c, solar_energy_kwh_m2_day, wind_speed_mean_m_s

This project is intentionally generic and contains no location-specific,
company-specific, or proprietary datasets.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "date",
    "temperature_mean_c",
    "solar_energy_kwh_m2_day",
    "wind_speed_mean_m_s",
}


@dataclass(frozen=True)
class ProfileConfig:
    latitude_deg: float = 35.0
    temperature_diurnal_range_c: float = 8.0
    temperature_peak_hour: float = 15.0
    wind_diurnal_strength: float = 0.18
    wind_noise_strength: float = 0.05
    random_seed: int = 42

    @classmethod
    def from_json(cls, path: Path | None) -> "ProfileConfig":
        if path is None:
            return cls()

        with path.open("r", encoding="utf-8") as handle:
            values = json.load(handle)

        unknown = set(values) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"Unknown configuration keys: {sorted(unknown)}")

        return cls(**values)


def read_daily_weather(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required input columns: {sorted(missing)}")

    frame = frame.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    frame = frame.sort_values("date").reset_index(drop=True)

    if frame["date"].duplicated().any():
        duplicates = frame.loc[frame["date"].duplicated(), "date"].dt.date.tolist()
        raise ValueError(f"Duplicate dates found: {duplicates[:5]}")

    numeric_columns = [
        "temperature_mean_c",
        "solar_energy_kwh_m2_day",
        "wind_speed_mean_m_s",
    ]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="raise")

    if frame[numeric_columns].isna().any().any():
        raise ValueError("Input contains missing numeric values.")
    if (frame["solar_energy_kwh_m2_day"] < 0).any():
        raise ValueError("Solar energy cannot be negative.")
    if (frame["wind_speed_mean_m_s"] < 0).any():
        raise ValueError("Wind speed cannot be negative.")

    return frame


def solar_hourly_weights(day_of_year: int, latitude_deg: float) -> np.ndarray:
    """
    Build 24 non-negative solar weights from approximate solar elevation.

    The weights sum to one, so multiplying them by daily solar energy preserves
    the original daily total exactly.
    """
    latitude = math.radians(float(np.clip(latitude_deg, -89.0, 89.0)))
    declination = math.radians(
        23.44 * math.sin(2.0 * math.pi * (284 + day_of_year) / 365.0)
    )

    weights = np.zeros(24, dtype=float)
    for hour in range(24):
        solar_hour = hour + 0.5
        hour_angle = math.radians(15.0 * (solar_hour - 12.0))
        elevation_factor = (
            math.sin(latitude) * math.sin(declination)
            + math.cos(latitude) * math.cos(declination) * math.cos(hour_angle)
        )
        weights[hour] = max(0.0, elevation_factor)

    total = weights.sum()
    if total <= 0.0:
        # Polar-night fallback: preserve the daily total without crashing.
        weights[:] = 1.0 / 24.0
    else:
        weights /= total

    return weights


def temperature_offsets(
    diurnal_range_c: float,
    peak_hour: float,
) -> np.ndarray:
    """
    Create a smooth 24-hour temperature cycle with an exact zero mean.
    """
    hours = np.arange(24, dtype=float) + 0.5
    amplitude = max(0.0, diurnal_range_c) / 2.0
    offsets = amplitude * np.cos(2.0 * np.pi * (hours - peak_hour) / 24.0)
    return offsets - offsets.mean()


def wind_multipliers(
    day_index: int,
    strength: float,
    noise_strength: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Create a positive hourly wind shape and normalize it to a mean of one.
    """
    hours = np.arange(24, dtype=float) + 0.5
    phase = 2.0 * np.pi * ((day_index % 11) / 11.0)
    cycle = np.sin(2.0 * np.pi * (hours - 14.0) / 24.0 + phase)
    noise = rng.normal(0.0, max(0.0, noise_strength), size=24)

    factors = 1.0 + max(0.0, strength) * cycle + noise
    factors = np.clip(factors, 0.05, None)
    return factors / factors.mean()


def build_hourly_profile(
    daily: pd.DataFrame,
    config: ProfileConfig,
) -> pd.DataFrame:
    rng = np.random.default_rng(config.random_seed)
    temp_shape = temperature_offsets(
        config.temperature_diurnal_range_c,
        config.temperature_peak_hour,
    )

    records: list[dict[str, object]] = []

    for day_index, row in daily.iterrows():
        date = pd.Timestamp(row["date"])
        solar_weights = solar_hourly_weights(
            int(date.dayofyear),
            config.latitude_deg,
        )
        wind_shape = wind_multipliers(
            day_index,
            config.wind_diurnal_strength,
            config.wind_noise_strength,
            rng,
        )

        for hour in range(24):
            records.append(
                {
                    "timestamp": date + pd.Timedelta(hours=hour),
                    "temperature_c": (
                        float(row["temperature_mean_c"]) + temp_shape[hour]
                    ),
                    "solar_ghi_kw_m2": (
                        float(row["solar_energy_kwh_m2_day"])
                        * solar_weights[hour]
                    ),
                    "wind_speed_m_s": (
                        float(row["wind_speed_mean_m_s"]) * wind_shape[hour]
                    ),
                }
            )

    hourly = pd.DataFrame.from_records(records)
    verify_daily_conservation(daily, hourly)
    return hourly


def verify_daily_conservation(
    daily: pd.DataFrame,
    hourly: pd.DataFrame,
    tolerance: float = 1e-8,
) -> None:
    check = hourly.copy()
    check["date"] = check["timestamp"].dt.normalize()

    aggregate = check.groupby("date", as_index=False).agg(
        temperature_mean_c=("temperature_c", "mean"),
        solar_energy_kwh_m2_day=("solar_ghi_kw_m2", "sum"),
        wind_speed_mean_m_s=("wind_speed_m_s", "mean"),
    )

    expected = daily.copy()
    expected["date"] = expected["date"].dt.normalize()
    expected = expected[
        [
            "date",
            "temperature_mean_c",
            "solar_energy_kwh_m2_day",
            "wind_speed_mean_m_s",
        ]
    ]

    merged = expected.merge(aggregate, on="date", suffixes=("_expected", "_actual"))
    for metric in (
        "temperature_mean_c",
        "solar_energy_kwh_m2_day",
        "wind_speed_mean_m_s",
    ):
        difference = np.abs(
            merged[f"{metric}_expected"] - merged[f"{metric}_actual"]
        )
        if (difference > tolerance).any():
            raise RuntimeError(f"Daily conservation check failed for {metric}.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert generic daily weather data into an hourly profile."
    )
    parser.add_argument("input_csv", type=Path, help="Daily input CSV file.")
    parser.add_argument("output_csv", type=Path, help="Hourly output CSV file.")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional JSON configuration file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = ProfileConfig.from_json(args.config)
    daily = read_daily_weather(args.input_csv)
    hourly = build_hourly_profile(daily, config)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    hourly.to_csv(args.output_csv, index=False, float_format="%.6f")
    print(f"Wrote {len(hourly):,} hourly rows to {args.output_csv}")


if __name__ == "__main__":
    main()
