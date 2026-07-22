#!/usr/bin/env python3
"""Generate a synthetic one-year daily dataset for demonstrations."""

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    output = Path(__file__).with_name("sample_daily_weather.csv")
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    day = np.arange(len(dates), dtype=float)
    rng = np.random.default_rng(7)

    seasonal = np.sin(2.0 * np.pi * (day - 90.0) / 365.0)

    frame = pd.DataFrame(
        {
            "date": dates,
            "temperature_mean_c": 12.0 + 13.0 * seasonal + rng.normal(0, 1.5, len(dates)),
            "solar_energy_kwh_m2_day": np.clip(
                4.0 + 2.3 * seasonal + rng.normal(0, 0.25, len(dates)),
                0.2,
                None,
            ),
            "wind_speed_mean_m_s": np.clip(
                4.5 + 0.8 * np.sin(2.0 * np.pi * day / 17.0)
                + rng.normal(0, 0.3, len(dates)),
                0.1,
                None,
            ),
        }
    )
    frame.to_csv(output, index=False, float_format="%.4f")
    print(f"Created {output}")


if __name__ == "__main__":
    main()
