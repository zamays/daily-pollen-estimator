# How Good Are Pollen Forecasts?

SI 507 capstone project. It measures how well a **public pollen forecast** predicts
**measured** daily pollen counts, then builds a simple **weather-driven model** and checks
whether it does better.

> **Status (check-in, Dec 2026):** measured-count loader, `PollenSeries` data structure, CLI
> and tests are working. Forecast download, the weather-driven model and the evaluation come
> next. See [SPEC.md](SPEC.md) for the full plan.

## Why

I'm affected by pollen and interested in prediction and public information. Pollen
apps show forecasts, but how often are they right? Measured counts let us check.

## Data

| Source | What | Access |
|---|---|---|
| [MeteoSwiss open data](https://opendatadocs.meteoswiss.ch/a-data-groundbased/a7-pollen-stations) | **Measured** daily pollen counts at 15 Swiss stations, 7 taxa, from 1969–1993 to yesterday | Free CSV, no key. Source: MeteoSwiss |
| [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CAMS European pollen forecast) | **Forecast** alder, birch and grass pollen, 2022 onward | Free JSON API, no key. Planned |
| [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | Daily temperature, rain, wind, humidity (the weather that drives pollen) | Free JSON API, no key. Planned |

Switzerland is used because it is one of the few places where both measured counts and a
public forecast are free to download. US counts (National Allergy Bureau) are not freely
available.

Data is downloaded on first use into `data/raw/` (git-ignored) and read from there after that.

## Install

Requires Python 3.13.

```bash
git clone https://github.com/zamays/daily-pollen-estimator.git
cd daily-pollen-estimator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Get the data and run the interface

The first run downloads the station's files (about 0.5 MB each).

```bash
python -m pollen stations                                   # list monitoring stations
python -m pollen load --station PBE                         # load Bern, print record counts
python -m pollen top --station PBE --taxon birch --year 2024 -k 5   # worst birch days in 2024
```

## Run the tests

```bash
pytest
```

The tests use small built-in samples and do not need the internet.

## Project layout

```
src/pollen/taxa.py        Pollen types and their data-source column codes
src/pollen/series.py      PollenSeries: sorted dates + prefix sums + top-k heap
src/pollen/meteoswiss.py  Download, cache and parse MeteoSwiss measured counts
src/pollen/cli.py         Command-line interface
tests/                    pytest suite
SPEC.md                   What the system claims, data contract, DS&A decision
AI_LOG.md                 Record of AI use
```

## Attribution

Measured pollen data: Source: MeteoSwiss. Forecast data: CAMS European air quality
ensemble via Open-Meteo (CC BY 4.0).
