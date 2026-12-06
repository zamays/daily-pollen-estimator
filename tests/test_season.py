"""Tests for season timing."""

from datetime import date, timedelta

import pytest

from pollen.season import Season, all_seasons, season_for_year
from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon


def series_from(year_counts):
    recs = []
    for year, counts in year_counts.items():
        start = date(year, 4, 1)
        recs += [DailyCount(start + timedelta(days=i), c) for i, c in enumerate(counts)]
    return PollenSeries("TST", Taxon.BIRCH, recs)


def test_season_start_peak_end():
    # 100 grains in total: 5% reached on day 0, 95% on day 3
    s = season_for_year(series_from({2024: [5, 10, 70, 10, 5]}), 2024)
    assert s.start == date(2024, 4, 1)
    assert s.peak_day == date(2024, 4, 3) and s.peak_count == 70
    assert s.end == date(2024, 4, 4)
    assert s.total == 100 and s.measured_days == 5 and s.length_days == 4


def test_year_without_pollen_has_no_season():
    series = series_from({2023: [0, 0, 0], 2024: [1, 2]})
    assert season_for_year(series, 2023) is None
    assert [s.year for s in all_seasons(series)] == [2024]


def test_season_invariants_are_enforced():
    d = date(2024, 4, 1)
    with pytest.raises(ValueError):
        Season(2024, d + timedelta(5), d, d, 1, 10, 5)
    with pytest.raises(ValueError):
        Season(2024, d, d, d, 11, 10, 5)
    with pytest.raises(ValueError):
        Season(2023, d, d, d, 1, 10, 5)
