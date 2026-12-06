"""Shared synthetic data for tests: no network access needed."""

import math
import random
from datetime import date, timedelta

import pytest

from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon
from pollen.weather import WeatherDay, WeatherSeries


def synthetic(years=range(2000, 2004), seed=7):
    """Weather with a seasonal temperature cycle, and birch counts that peak once enough
    warmth has accumulated (GDD around 250) and drop on rainy days."""
    rng = random.Random(seed)
    weather = {}
    day = date(min(years), 1, 1)
    while day <= date(max(years), 12, 31):
        doy = day.timetuple().tm_yday
        tmean = 10 - 12 * math.cos(2 * math.pi * (doy - 15) / 365) + rng.gauss(0, 2) + (day.year - 2000)
        rain = max(0.0, rng.gauss(0, 4))
        weather[day] = WeatherDay(tmean, rain, 10 + rng.random() * 30, 60 + rng.random() * 30)
        day += timedelta(days=1)
    ws = WeatherSeries(weather)
    records = []
    for d, w in weather.items():
        g = ws.gdd(d, Taxon.BIRCH.gdd_base)
        level = 400 * math.exp(-((g - 250) / 80) ** 2) / (1 + w.precip)
        records.append(DailyCount(d, int(level * rng.uniform(0.6, 1.4))))
    return PollenSeries("SYN", Taxon.BIRCH, records), ws


@pytest.fixture(scope="session")
def synth():
    return synthetic()
