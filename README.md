# How Good Are Pollen Forecasts?

SI 507 capstone project. It measures how well the **CAMS public pollen forecast** predicts
**measured** daily pollen counts, and builds a **weather-driven model** to see whether it
does better. A Streamlit app and a command-line program let you explore the data.

- [SPEC.md](SPEC.md): what the system claims, data contract, DS&A decision, falsification line
- [AI_LOG.md](AI_LOG.md): record of AI use

## Install

Requires Python 3.11 or newer (developed on 3.13). Run these from a terminal:

```bash
git clone https://github.com/zamays/daily-pollen-estimator.git
cd daily-pollen-estimator
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements-lock.txt` pins the exact versions used during development
(`pip install -r requirements-lock.txt`).

## Get the data

There is nothing to download by hand. Every command fetches what it needs from free public
APIs (no keys) on first use and caches it in `data/raw/`. To fetch the main dataset now and
check that it loads:

```bash
python -m pollen load --station PBE
```

Expected output starts with `Station PBE: 68,… daily records across 7 pollen types`.
The first `evaluate` for a station also downloads about 20 years of daily weather and three
years of CAMS forecasts. The free Open-Meteo API allows a limited number of requests per
minute. If you hit the limit, the program waits a minute and retries on its own.

## Run the tests

```bash
pytest
```

All tests use small built-in or synthetic data, so they need no internet connection.

## Start the interface

**Streamlit app** (opens in your browser at http://localhost:8501):

```bash
streamlit run streamlit_app.py
```

| Tab | What it shows | DS&A used |
|---|---|---|
| Measured counts | Daily counts for a year, the year total and the *k* worst days | prefix-sum range totals, top-*k* min-heap |
| Season timing | Start, peak and end of every year's season | binary search over prefix sums |
| Forecast scorecard | CAMS vs. baselines vs. our model, same days, with charts | prefix-sum windows for climatology and recent counts, binary search in the thermal curve |
| Next days | Our model's estimate from the live weather forecast | same model |

**Command line:**

```bash
python -m pollen stations                                       # list stations
python -m pollen load --station PBE                             # load a station, count records
python -m pollen top --station PBE --taxon birch --year 2025 -k 5   # worst days of a year
python -m pollen season --station PBE --taxon birch --since 2015    # season start/peak/end
python -m pollen evaluate --station PBE --taxon birch           # forecast scorecard
python -m pollen forecast --station PBE                         # estimate for the next 3 days
```

Use `python -m pollen <command> --help` for every option. Pollen types: alder, birch, hazel,
beech, ash, oak, grass. The CAMS forecast covers alder, birch and grass only.

**Benchmark** for the DS&A decision:

```bash
python benchmarks/range_queries.py
```

## Findings

Trained on 2005–2022 and tested on the 2023–2025 seasons. For birch at Bern, all five
methods are scored on the same 679 days:

| Method | MAE (grains/m³) | log RMSE | Bias | Level right | High days caught | High calls right |
|---|---|---|---|---|---|---|
| Our model: weather + recent counts | 26.8 | **0.60** | −14.6 | 86% | 67% | 70% |
| Persistence (yesterday's count) | **26.2** | 0.62 | 0.3 | **89%** | 74% | 73% |
| CAMS public forecast | 27.6 | 0.90 | −26.1 | 76% | 42% | **93%** |
| Our model: weather only | 34.7 | 0.98 | −11.2 | 76% | 64% | 60% |
| Climatology (same dates, past years) | 45.4 | 0.99 | 16.2 | 76% | **91%** | 58% |

Across 15 cases (Bern, Zürich, Basel, Geneva and Lugano × birch, grass and alder), all
reproducible with `python -m pollen evaluate`:

- **CAMS underestimates.** Its bias is negative in all 15 cases. It caught 35–63% of the
  really high or very high birch days, 0–37% for grass and 0–19% for alder (none at 4 of 5
  stations). When it does say "high", it is usually right.
- **"Same as yesterday" is very hard to beat.** Persistence had the lowest log RMSE, or was
  within 0.05 of it, in all 15 cases. It also caught more high days than our model in every case.
- **Our model with recent counts** had a lower log RMSE than CAMS in all 15 cases. It was within
  0.02 of persistence in 9 of 15 (all 5 alder cases, 4 of 5 birch) and behind it for grass. It smooths out
  peaks, so it misses high days.
- **Our weather-only model** uses no measured counts, like CAMS. It had a lower log RMSE than
  CAMS for alder at 5 of 5 stations, grass at 3 of 5, and birch at only 1 of 5.

## Limitations

- **Switzerland only.** Measured US counts (National Allergy Bureau) are not freely available.
- **Best case for the forecast inputs.** Past days use observed weather as a stand-in for the
  weather forecast. The CAMS archive holds its shortest-range forecast, not one issued days
  ahead.
- **Change of counting method in 2023.** The model trains on manual counts (to 2022) and is
  tested on automatic counts (2023 on), which may differ in scale.
- **Off-season zeros.** Scores include off-season days, which are easy for every method.
  Level accuracy is therefore higher than in-season accuracy would be. The high-day columns
  focus on the days that matter.
- **Tests don't cover live APIs.** The tests use synthetic data, so they check the logic but
  not whether the live APIs keep the same format.

## Project layout

```
pollen/taxa.py         Pollen types, MeteoSwiss allergy levels, degree-day bases
pollen/series.py       PollenSeries: sorted dates + prefix sums + top-k heap  (DS&A)
pollen/season.py       Season start / peak / end per year
pollen/weather.py      WeatherSeries and growing degree days
pollen/meteoswiss.py   Download, cache and parse MeteoSwiss measured counts
pollen/openmeteo.py    Download, cache and parse CAMS forecasts and weather
pollen/model.py        Our model (ThermalCurve + PollenModel) and the baselines
pollen/evaluate.py     Scoring every method on the same days
pollen/pipeline.py     Loads everything one question needs (used by CLI and app)
pollen/cli.py          Command-line interface
streamlit_app.py       Streamlit app
benchmarks/            Timing for the DS&A decision
tests/                 pytest suite
```

## Data sources and attribution

- Measured pollen: [MeteoSwiss open data](https://opendatadocs.meteoswiss.ch/a-data-groundbased/a7-pollen-stations). Source: MeteoSwiss.
- Pollen forecast: CAMS European air quality ensemble via the [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CC BY 4.0).
- Weather: ERA5 reanalysis and weather forecasts via [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
- Allergy levels: MeteoSwiss, "Threshold values for pollen load classes of allergenic pollen types" (2024).
