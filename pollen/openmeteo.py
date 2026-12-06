"""Fetch the CAMS public pollen forecast and daily weather from Open-Meteo.

* Air Quality API (CAMS European pollen forecast): https://open-meteo.com/en/docs/air-quality-api
  Hourly alder, birch and grass pollen (grains/m³), available from 2023 onward.
* Historical Weather API (ERA5 reanalysis): https://open-meteo.com/en/docs/historical-weather-api
* Forecast API (for the "next days" estimate): https://open-meteo.com/en/docs

No API key is needed. Past-date responses are cached as JSON in ``data/raw/openmeteo/``.
Data: CAMS European air quality ensemble and ERA5, via Open-Meteo (CC BY 4.0).
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

from pollen.taxa import CAMS_VARIABLES, Taxon
from pollen.weather import WeatherDay, WeatherSeries

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = PROJECT_ROOT / "data" / "raw" / "openmeteo"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_WEATHER = "temperature_2m_mean,precipitation_sum,wind_speed_10m_max,relative_humidity_2m_mean"
MIN_HOURS = 18  # a forecast day needs at least this many of its 24 hourly values
RETRIES = 2  # the free API allows a limited number of requests per minute
RETRY_WAIT_S = 61


def _get_json(url: str, params: dict, cache: bool) -> dict:
    """GET ``url`` and return JSON, reading from / writing to the cache when ``cache``."""
    key = hashlib.sha1(json.dumps([url, params], sort_keys=True).encode()).hexdigest()[:16]
    path = CACHE_DIR / f"{key}.json"
    if cache and path.exists():
        return json.loads(path.read_text())
    for attempt in range(RETRIES + 1):
        resp = requests.get(url, params=params, timeout=120)
        if resp.status_code != 429 or attempt == RETRIES:
            break
        print(f"Open-Meteo rate limit reached; waiting {RETRY_WAIT_S} s before retrying…", file=sys.stderr)
        time.sleep(RETRY_WAIT_S)
    if resp.status_code != 200:
        reason = resp.json().get("reason", resp.text) if resp.headers.get("content-type", "").startswith("application/json") else resp.text
        raise RuntimeError(f"Open-Meteo request failed ({resp.status_code}): {reason}")
    data = resp.json()
    if cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return data


def daily_means_6utc(times: list[str], values: list[float | None]) -> dict[date, float]:
    """Average hourly values into days running 06:00 UTC to 05:59 UTC the next day.

    This matches how MeteoSwiss defines its daily mean. Hours with no value (None) are
    skipped; a day with fewer than ``MIN_HOURS`` values is left out.
    """
    sums: dict[date, float] = {}
    counts: dict[date, int] = {}
    for t, v in zip(times, values):
        if v is None:
            continue
        day = (datetime.fromisoformat(t) - timedelta(hours=6)).date()
        sums[day] = sums.get(day, 0.0) + v
        counts[day] = counts.get(day, 0) + 1
    return {d: sums[d] / counts[d] for d in sums if counts[d] >= MIN_HOURS}


def fetch_cams_daily(lat: float, lon: float, taxon: Taxon, start: date, end: date) -> dict[date, float]:
    """CAMS forecast daily means (6–6 UTC) for ``taxon`` from ``start`` to ``end``."""
    if taxon not in CAMS_VARIABLES:
        raise ValueError(f"CAMS does not forecast {taxon.label}")
    var = CAMS_VARIABLES[taxon]
    out: dict[date, float] = {}
    for year in range(start.year, end.year + 1):  # one request per year keeps responses small
        a, b = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
        params = {
            "latitude": round(lat, 4), "longitude": round(lon, 4), "hourly": var,
            "start_date": a.isoformat(), "end_date": (b + timedelta(days=1)).isoformat(),
            "timezone": "UTC",
        }
        data = _get_json(AIR_URL, params, cache=b < date.today() - timedelta(days=2))
        daily = daily_means_6utc(data["hourly"]["time"], data["hourly"][var])
        out.update({d: v for d, v in daily.items() if a <= d <= b})
    return out


def parse_daily_weather(data: dict) -> dict[date, WeatherDay]:
    """Turn an Open-Meteo ``daily`` block into WeatherDay records, skipping incomplete days."""
    d = data["daily"]
    out: dict[date, WeatherDay] = {}
    for i, t in enumerate(d["time"]):
        vals = (d["temperature_2m_mean"][i], d["precipitation_sum"][i],
                d["wind_speed_10m_max"][i], d["relative_humidity_2m_mean"][i])
        if None not in vals:
            out[date.fromisoformat(t)] = WeatherDay(*map(float, vals))
    return out


def fetch_weather(lat: float, lon: float, start_year: int, end_year: int) -> WeatherSeries:
    """Daily weather (ERA5 reanalysis) for whole years ``start_year``..``end_year``."""
    end = min(date(end_year, 12, 31), date.today() - timedelta(days=3))
    params = {
        "latitude": round(lat, 4), "longitude": round(lon, 4),
        "start_date": f"{start_year}-01-01", "end_date": end.isoformat(),
        "daily": DAILY_WEATHER, "timezone": "UTC",
    }
    data = _get_json(ARCHIVE_URL, params, cache=end.year < date.today().year)
    return WeatherSeries(parse_daily_weather(data))


def fetch_weather_to_date(lat: float, lon: float, forecast_days: int = 3) -> WeatherSeries:
    """This year's weather from January 1 through ``forecast_days`` days ahead.

    Past days come from the reanalysis archive; the last week and the coming days come from
    the weather forecast, which overrides the archive where they overlap.
    """
    today = date.today()
    days: dict[date, WeatherDay] = {}
    archive_end = today - timedelta(days=7)
    if archive_end >= date(today.year, 1, 1):
        params = {
            "latitude": round(lat, 4), "longitude": round(lon, 4),
            "start_date": f"{today.year}-01-01", "end_date": archive_end.isoformat(),
            "daily": DAILY_WEATHER, "timezone": "UTC",
        }
        days.update(parse_daily_weather(_get_json(ARCHIVE_URL, params, cache=False)))
    params = {
        "latitude": round(lat, 4), "longitude": round(lon, 4), "daily": DAILY_WEATHER,
        "timezone": "UTC", "past_days": 7, "forecast_days": forecast_days + 1,
    }
    days.update(parse_daily_weather(_get_json(FORECAST_URL, params, cache=False)))
    return WeatherSeries(days)
