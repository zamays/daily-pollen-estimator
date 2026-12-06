"""Glue that downloads everything one question needs and runs the analysis.

The CLI and the Streamlit app both call these functions, so they always agree.
"""

from __future__ import annotations

from datetime import date, timedelta

from pollen import meteoswiss, openmeteo
from pollen.evaluate import Evaluation, evaluate, fit_models
from pollen.series import PollenSeries
from pollen.taxa import CAMS_VARIABLES, Taxon

DEFAULT_TRAIN = frozenset(range(2005, 2023))   # manual counting era
DEFAULT_TEST = frozenset({2023, 2024, 2025})   # automatic counters + CAMS archive


def load_series(station: str, taxon: Taxon) -> PollenSeries:
    """Measured counts for one station and taxon."""
    return meteoswiss.load_station_daily(station)[taxon]


def run_evaluation(station: str, taxon: Taxon, train_years=DEFAULT_TRAIN, test_years=DEFAULT_TEST) -> Evaluation:
    """Download measured counts, weather and (if available) the CAMS forecast, then evaluate."""
    st = meteoswiss.find_station(station)
    series = load_series(st.code, taxon)
    years = set(train_years) | set(test_years)
    weather = openmeteo.fetch_weather(st.lat, st.lon, min(years), max(years))
    cams = None
    if taxon in CAMS_VARIABLES:
        start, end = date(min(test_years), 1, 1), date(max(test_years), 12, 31)
        cams = openmeteo.fetch_cams_daily(st.lat, st.lon, taxon, start, end)
    return evaluate(series, weather, cams, set(train_years), set(test_years))


def forecast_next_days(station: str, days: int = 3, train_years=DEFAULT_TRAIN) -> list[dict]:
    """Our model's estimate for today and the next ``days`` days, for every taxon.

    Uses the live weather forecast and MeteoSwiss's latest measured counts.
    """
    st = meteoswiss.find_station(station)
    all_series = meteoswiss.load_station_daily(st.code)
    history = openmeteo.fetch_weather(st.lat, st.lon, min(train_years), max(train_years))
    current = openmeteo.fetch_weather_to_date(st.lat, st.lon, forecast_days=days)
    rows = []
    today = date.today()
    for taxon, series in all_series.items():
        model = fit_models(series, history, frozenset(train_years))["model_recent"]
        for offset in range(days + 1):
            day = today + timedelta(days=offset)
            value = model.predict(day, series, current)
            if value is not None:
                rows.append({"day": day, "taxon": taxon.label, "estimate": value, "level": taxon.level(value)})
    return rows
