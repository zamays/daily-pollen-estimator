"""Tests for PollenSeries: invariants, prefix-sum range queries, binary search and top-k heap."""

import random
from datetime import date, timedelta

import pytest

from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon

D = date(2024, 4, 1)


def make(counts, start=D, skip=()):
    recs = [DailyCount(start + timedelta(days=i), c) for i, c in enumerate(counts) if i not in skip]
    return PollenSeries("TST", Taxon.BIRCH, recs)


def random_series(seed, n=400, gaps=60):
    rng = random.Random(seed)
    counts = [rng.choice([0, 0, rng.randint(0, 500)]) for _ in range(n)]
    return make(counts, skip=set(rng.sample(range(n), gaps))), rng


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


def test_range_queries_outside_and_reversed():
    s = make([5, 5])
    assert s.range_total(D - timedelta(10), D - timedelta(5)) == 0
    assert s.range_total(D + timedelta(1), D) == 0
    assert s.range_count(D + timedelta(1), D) == 0
    assert s.range_mean(D - timedelta(10), D - timedelta(5)) is None


def test_missing_days_are_not_zero_filled():
    s = make([3, 99, 7], skip={1})
    assert s.get(D + timedelta(1)) is None
    assert s.range_total(D, D + timedelta(2)) == 10
    assert s.range_count(D, D + timedelta(2)) == 2
    assert s.range_mean(D, D + timedelta(2)) == 5


def test_range_queries_match_brute_force_on_random_data():
    """Catches off-by-one binary-search bugs (e.g. bisect_left for the end date)."""
    s, rng = random_series(507)
    for _ in range(300):
        a, b = sorted(rng.sample(range(-20, 420), 2))
        start, end = D + timedelta(a), D + timedelta(b)
        inside = [c for d, c in zip(s.dates, s.counts) if start <= d <= end]
        assert s.range_total(start, end) == sum(inside)
        assert s.range_count(start, end) == len(inside)
        assert [r.count for r in s.between(start, end)] == inside


def test_day_reaching_fraction_matches_brute_force():
    """The binary search over prefix sums must find the first day the running total reaches
    the target, not the day after it."""
    s, rng = random_series(11)
    for _ in range(200):
        a, b = sorted(rng.sample(range(0, 400), 2))
        start, end = D + timedelta(a), D + timedelta(b)
        frac = rng.choice([0.05, 0.5, 0.95, 1.0, rng.random() or 0.3])
        days = [(d, c) for d, c in zip(s.dates, s.counts) if start <= d <= end]
        total = sum(c for _, c in days)
        expected, running = None, 0
        for d, c in days:
            running += c
            if total and running >= frac * total:
                expected = d
                break
        assert s.day_reaching_fraction(start, end, frac) == expected


def test_day_reaching_fraction_rejects_bad_fraction():
    with pytest.raises(ValueError):
        make([1, 2]).day_reaching_fraction(D, D + timedelta(1), 0)


def test_top_days_matches_full_sort():
    """Catches heap bugs such as keeping the k smallest days instead of the k largest."""
    rng = random.Random(1)
    s = make([rng.randint(0, 1000) for _ in range(200)])
    for k in (1, 7, 50, 250):
        expected = sorted(zip(s.counts, s.dates), key=lambda p: (-p[0], p[1]))[:k]
        assert [(d.count, d.day) for d in s.top_days(k)] == expected


def test_top_days_respects_date_window_and_ties():
    s = make([9, 9, 1, 9, 50])
    got = s.top_days(2, end=D + timedelta(3))
    assert [d.day for d in got] == [D, D + timedelta(1)]  # ties -> earlier date first
    assert s.top_days(0) == []


def test_years():
    s = PollenSeries("TST", Taxon.BIRCH, [DailyCount(date(2021, 5, 1), 1), DailyCount(date(2019, 5, 1), 1)])
    assert s.years() == [2019, 2021]
