import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from weather_profile_builder import ProfileConfig, build_hourly_profile


def test_output_length_and_daily_preservation():
    daily = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-06-01", "2025-06-02"]),
            "temperature_mean_c": [20.0, 22.0],
            "solar_energy_kwh_m2_day": [6.0, 5.5],
            "wind_speed_mean_m_s": [4.0, 5.0],
        }
    )

    hourly = build_hourly_profile(daily, ProfileConfig())
    assert len(hourly) == 48

    hourly["date"] = hourly["timestamp"].dt.normalize()
    grouped = hourly.groupby("date").agg(
        temperature=("temperature_c", "mean"),
        solar=("solar_ghi_kw_m2", "sum"),
        wind=("wind_speed_m_s", "mean"),
    )

    assert np.allclose(grouped["temperature"], [20.0, 22.0])
    assert np.allclose(grouped["solar"], [6.0, 5.5])
    assert np.allclose(grouped["wind"], [4.0, 5.0])
