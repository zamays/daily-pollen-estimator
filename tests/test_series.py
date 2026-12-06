"""Tests for PollenSeries: invariants, range totals and top-k days."""

import random
from datetime import date, timedelta

import pytest

from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon

D = date(2024, 4, 1)


def make(counts, start=D, skip=()):
    recs = [DailyCount(start + timedelta(days=i), c) for i, c in enumerate(counts) if i not in skip]
    return PollenSeries("TST", Taxon.BIRCH, recs)


def test_records_are_sorted_and_prefix_is_consistent():
    recs = [DailyCount(D + timedelta(days=i), c) for i, c in [(2, 30), (0, 10), (1, 20)]]
    s = PollenSeries("TST", Taxon.BIRCH, recs)
    assert s.dates == [D, D + timedelta(1), D + timedelta(2)]
    assert s.prefix == [0, 10, 30, 60]


def test_rejects_duplicate_day():
    with pytest.raises(ValueError, match="Duplicate"):
        PollenSeries("TST", Taxon.BIRCH, [DailyCount(D, 1), DailyCount(D, 2)])


def test_rejects_negative_count():
    with pytest.raises(ValueError, match="Negative"):
        PollenSeries("TST", Taxon.BIRCH, [DailyCount(D, -1)])


def test_range_total_includes_both_endpoints():
    s = make([1, 2, 4, 8, 16])
    assert s.range_total(D + timedelta(1), D + timedelta(3)) == 2 + 4 + 8


def test_range_total_outside_and_reversed():
    s = make([5, 5])
    assert s.range_total(D - timedelta(10), D - timedelta(5)) == 0
    assert s.range_total(D + timedelta(1), D) == 0


def test_missing_days_are_not_zero_filled():
    s = make([3, 99, 7], skip={1})
    assert s.get(D + timedelta(1)) is None
    assert s.range_total(D, D + timedelta(2)) == 10


def test_range_total_matches_brute_force_on_random_data():
    """Catches off-by-one bisect bugs (e.g. bisect_left for the end date)."""
    rng = random.Random(507)
    counts = [rng.randint(0, 500) for _ in range(400)]
    s = make(counts, skip=set(rng.sample(range(400), 60)))
    for _ in range(300):
        a, b = sorted(rng.sample(range(-20, 420), 2))
        start, end = D + timedelta(a), D + timedelta(b)
        expected = sum(c for d, c in zip(s.dates, s.counts) if start <= d <= end)
        assert s.range_total(start, end) == expected


def test_top_days_matches_full_sort():
    """Catches heap bugs such as keeping the k smallest days instead of the k largest."""
    rng = random.Random(1)
    counts = [rng.randint(0, 1000) for _ in range(200)]
    s = make(counts)
    expected = sorted(zip(s.counts, s.dates), key=lambda p: (-p[0], p[1]))[:7]
    got = s.top_days(7)
    assert [(d.count, d.day) for d in got] == expected


def test_top_days_respects_date_window_and_ties():
    s = make([9, 9, 1, 9, 50])
    got = s.top_days(2, end=D + timedelta(3))
    assert [d.day for d in got] == [D, D + timedelta(1)]  # ties -> earlier date first
    assert s.top_days(0) == []
