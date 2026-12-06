"""Time date-range totals: prefix sums + binary search (chosen) vs. a dict with a scan.

Run:  python benchmarks/range_queries.py

The workload is the climatology baseline for one station: for every day of three test
years, sum a 7-day window in each of 18 training years (about 20,000 range queries).
"""

from __future__ import annotations

import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pollen.series import DailyCount, PollenSeries  # noqa: E402
from pollen.taxa import Taxon  # noqa: E402


def scan_total(counts_by_day: dict[date, int], start: date, end: date) -> int:
    """The alternative: look at every stored day. O(n) per query."""
    return sum(c for d, c in counts_by_day.items() if start <= d <= end)


def main() -> None:
    rng = random.Random(0)
    first = date(1990, 1, 1)
    records = [DailyCount(first + timedelta(days=i), rng.randint(0, 300)) for i in range(13_000)]
    series = PollenSeries("BENCH", Taxon.BIRCH, records)
    as_dict = {r.day: r.count for r in records}

    queries = []
    for offset in range(3 * 365):
        day = date(2023, 1, 1) + timedelta(days=offset)
        for y in range(2005, 2023):
            centre = date(y, day.month, min(day.day, 28))
            queries.append((centre - timedelta(days=3), centre + timedelta(days=3)))

    t0 = time.perf_counter()
    fast = [series.range_total(a, b) for a, b in queries]
    t_fast = time.perf_counter() - t0

    sample = queries[:: max(1, len(queries) // 2000)]  # the scan is slow; time a sample and scale up
    t0 = time.perf_counter()
    slow = [scan_total(as_dict, a, b) for a, b in sample]
    t_slow = (time.perf_counter() - t0) * len(queries) / len(sample)

    assert slow == [series.range_total(a, b) for a, b in sample]
    print(f"{len(records):,} stored days, {len(queries):,} range queries")
    print(f"prefix sums + binary search: {t_fast:8.3f} s")
    print(f"dict + scan (estimated):     {t_slow:8.3f} s  ({t_slow / t_fast:,.0f}x slower)")


if __name__ == "__main__":
    main()
