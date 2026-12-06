"""PollenSeries: one station's daily pollen counts for one taxon.

The series is stored as a sorted array of dates with a parallel prefix-sum array, so a
date-range total is two binary searches plus one subtraction (O(log n)) instead of a scan
over every day (O(n)). The same prefix sums answer "on which day had X% of the season's
pollen been released?" with one more binary search. Top-k worst days use a size-k min-heap
(O(m log k)).
"""

from __future__ import annotations

import heapq
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date
from typing import Iterable

from pollen.taxa import Taxon


@dataclass(frozen=True)
class DailyCount:
    """One measured daily mean pollen concentration, in grains per cubic metre."""

    day: date
    count: int


class PollenSeries:
    """Daily pollen counts for a single station and taxon.

    Invariants (checked in ``__init__``):
      * ``dates`` is strictly increasing, so there is at most one count per day.
      * Every count is a non-negative integer.
      * ``len(prefix) == len(dates) + 1`` and ``prefix[i]`` is the sum of the first
        ``i`` counts, so ``prefix[0] == 0`` and ``prefix`` never decreases.

    Days with no measurement are absent from the series, not stored as zero.
    """

    def __init__(self, station: str, taxon: Taxon, records: Iterable[DailyCount]):
        self.station = station
        self.taxon = taxon
        ordered = sorted(records, key=lambda r: r.day)
        self.dates: list[date] = []
        self.counts: list[int] = []
        for rec in ordered:
            if rec.count < 0:
                raise ValueError(f"Negative count on {rec.day}: {rec.count}")
            if self.dates and rec.day == self.dates[-1]:
                raise ValueError(f"Duplicate measurement for {rec.day}")
            self.dates.append(rec.day)
            self.counts.append(int(rec.count))
        self.prefix: list[int] = [0]
        for c in self.counts:
            self.prefix.append(self.prefix[-1] + c)

    def __len__(self) -> int:
        return len(self.dates)

    def __repr__(self) -> str:
        span = f"{self.dates[0]}..{self.dates[-1]}" if self.dates else "empty"
        return f"PollenSeries({self.station}, {self.taxon.label}, {len(self)} days, {span})"

    def _bounds(self, start: date | None, end: date | None) -> tuple[int, int]:
        """Index range [lo, hi) of measured days with start <= day <= end. O(log n)."""
        lo = 0 if start is None else bisect_left(self.dates, start)
        hi = len(self.dates) if end is None else bisect_right(self.dates, end)
        return lo, max(lo, hi)

    def years(self) -> list[int]:
        """Calendar years with at least one measured day, ascending."""
        return sorted({d.year for d in self.dates})

    def get(self, day: date) -> int | None:
        """Return the count on ``day``, or None if that day was not measured. O(log n)."""
        i = bisect_left(self.dates, day)
        if i < len(self.dates) and self.dates[i] == day:
            return self.counts[i]
        return None

    def between(self, start: date, end: date) -> list[DailyCount]:
        """Measured days with ``start <= day <= end``, in date order. O(log n + m)."""
        lo, hi = self._bounds(start, end)
        return [DailyCount(self.dates[i], self.counts[i]) for i in range(lo, hi)]

    def range_total(self, start: date, end: date) -> int:
        """Sum of counts for measured days with ``start <= day <= end``. O(log n)."""
        lo, hi = self._bounds(start, end)
        return self.prefix[hi] - self.prefix[lo]

    def range_count(self, start: date, end: date) -> int:
        """Number of measured days with ``start <= day <= end``. O(log n)."""
        lo, hi = self._bounds(start, end)
        return hi - lo

    def range_mean(self, start: date, end: date) -> float | None:
        """Mean count over measured days in [start, end], or None if none were measured."""
        n = self.range_count(start, end)
        return self.range_total(start, end) / n if n else None

    def day_reaching_fraction(self, start: date, end: date, fraction: float) -> date | None:
        """First measured day in [start, end] by which ``fraction`` of the range's total
        pollen had been counted, or None if the total is zero.

        Binary search over the prefix sums: O(log n). ``fraction`` must be in (0, 1].
        """
        if not 0 < fraction <= 1:
            raise ValueError("fraction must be in (0, 1]")
        lo, hi = self._bounds(start, end)
        total = self.prefix[hi] - self.prefix[lo]
        if total == 0:
            return None
        target = self.prefix[lo] + fraction * total
        i = bisect_left(self.prefix, target, lo + 1, hi + 1)
        return self.dates[i - 1]

    def top_days(self, k: int, start: date | None = None, end: date | None = None) -> list[DailyCount]:
        """The ``k`` highest-count days in [start, end], highest first.

        Uses a min-heap of size k: O(m log k) for m days in the range.
        Ties are broken by the earlier date.
        """
        if k <= 0:
            return []
        lo, hi = self._bounds(start, end)
        heap: list[tuple[int, int, int]] = []  # (count, -ordinal, index): smallest kept on top
        for i in range(lo, hi):
            item = (self.counts[i], -self.dates[i].toordinal(), i)
            if len(heap) < k:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)
        best = sorted(heap, reverse=True)
        return [DailyCount(self.dates[i], self.counts[i]) for _, _, i in best]
