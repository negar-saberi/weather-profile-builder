# Generic Weather Profile Builder

A clean, general-purpose Python project that converts daily weather records into
hourly profiles.

This repository is designed as an independent portfolio project. It contains no
private datasets, customer names, company paths, proprietary coordinates, or
organization-specific output formats.

## Features

- Reads a simple daily CSV.
- Produces 24 hourly records for every input day.
- Preserves each daily:
  - mean temperature,
  - total solar energy,
  - mean wind speed.
- Uses an approximate solar-elevation curve for daylight distribution.
- Creates smooth configurable temperature and wind profiles.
- Includes deterministic randomization through a seed.
- Includes validation and a unit test.

## Input format

```csv
date,temperature_mean_c,solar_energy_kwh_m2_day,wind_speed_mean_m_s
2025-01-01,4.2,2.1,3.8
2025-01-02,5.0,2.4,4.1
```

## Installation

```bash
python -m venv .venv
```

Activate the environment, then run:

```bash
pip install -r requirements.txt
```

## Create demonstration data

```bash
python examples/generate_sample_data.py
```

## Generate an hourly profile

```bash
python src/weather_profile_builder.py \
  examples/sample_daily_weather.csv \
  output/hourly_weather.csv \
  --config config.example.json
```

A 365-day input produces 8,760 output rows.

## Configuration

`config.example.json`:

```json
{
  "latitude_deg": 35.0,
  "temperature_diurnal_range_c": 8.0,
  "temperature_peak_hour": 15.0,
  "wind_diurnal_strength": 0.18,
  "wind_noise_strength": 0.05,
  "random_seed": 42
}
```

## Run tests

```bash
pytest
```

## Publishing checklist

Before uploading any portfolio project:

1. Use only public or synthetic data.
2. Remove internal names, paths, credentials, coordinates, and customer details.
3. Do not copy code from an employer-owned repository.
4. Check your employment agreement and confidentiality obligations.
5. Obtain written permission when ownership is uncertain.

## License

MIT
