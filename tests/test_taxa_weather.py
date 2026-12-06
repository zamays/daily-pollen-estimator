"""Tests for allergy levels and growing degree days."""

from datetime import date, timedelta

import pytest

from pollen.taxa import LEVEL_NAMES, Taxon
from pollen.weather import WeatherDay, WeatherSeries


@pytest.mark.parametrize("value, level", [
    (0, 0), (0.9, 0), (1, 1), (10, 1), (10.9, 1), (11, 2), (69, 2), (70, 3), (299.9, 3), (300, 4), (5000, 4),
])
def test_birch_levels_match_meteoswiss_table(value, level):
    assert Taxon.BIRCH.level(value) == level


def test_grass_has_its_own_thresholds():
    assert LEVEL_NAMES[Taxon.GRASS.level(50)] == "high"
    assert LEVEL_NAMES[Taxon.BIRCH.level(50)] == "moderate"


def test_taxon_from_name():
    assert Taxon.from_name(" Birch ") is Taxon.BIRCH
    with pytest.raises(ValueError, match="Unknown taxon"):
        Taxon.from_name("ragweed")


def test_gdd_accumulates_above_base_and_resets_on_january_first():
    days = {}
    d = date(2023, 12, 30)
    for t in [10, 3, 8, 6]:  # Dec 30, Dec 31, Jan 1, Jan 2
        days[d] = WeatherDay(t, 0, 0, 50)
        d += timedelta(days=1)
    w = WeatherSeries(days)
    assert w.gdd(date(2023, 12, 31), base=5) == 5 + 0
    assert w.gdd(date(2024, 1, 1), base=5) == 3
    assert w.gdd(date(2024, 1, 2), base=5) == 3 + 1
    assert w.gdd(date(2024, 1, 2), base=0) == 8 + 6
    assert w.gdd(date(2024, 5, 1), base=5) is None
