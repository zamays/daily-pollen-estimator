"""Pollen season timing: when each year's season started, peaked and ended."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from pollen.series import PollenSeries

START_FRACTION = 0.05
END_FRACTION = 0.95


@dataclass(frozen=True)
class Season:
    """One year's pollen season for a station and taxon.

    The season starts on the day 5% of the year's measured total had been counted and ends
    on the day 95% had been counted (a common definition in pollen research).

    Invariants: ``start <= end``; ``start``, ``end`` and ``peak_day`` fall in ``year``;
    ``0 <= peak_count <= total``.
    """

    year: int
    start: date
    end: date
    peak_day: date
    peak_count: int
    total: int
    measured_days: int

    def __post_init__(self):
        if self.start > self.end:
            raise ValueError("season start is after its end")
        if not (self.start.year == self.end.year == self.peak_day.year == self.year):
            raise ValueError("season dates must fall in the season's year")
        if not 0 <= self.peak_count <= self.total:
            raise ValueError("peak count must be between 0 and the season total")

    @property
    def length_days(self) -> int:
        """Days from start to end, inclusive."""
        return (self.end - self.start).days + 1


def season_for_year(series: PollenSeries, year: int) -> Season | None:
    """The season in ``year``, or None if no pollen was counted that year. O(log n + m) for m days in the year."""
    jan1, dec31 = date(year, 1, 1), date(year, 12, 31)
    total = series.range_total(jan1, dec31)
    if total == 0:
        return None
    (peak,) = series.top_days(1, jan1, dec31)
    return Season(
        year=year,
        start=series.day_reaching_fraction(jan1, dec31, START_FRACTION),
        end=series.day_reaching_fraction(jan1, dec31, END_FRACTION),
        peak_day=peak.day,
        peak_count=peak.count,
        total=total,
        measured_days=series.range_count(jan1, dec31),
    )


def all_seasons(series: PollenSeries) -> list[Season]:
    """Seasons for every year with pollen counted, ascending by year."""
    return [s for y in series.years() if (s := season_for_year(series, y)) is not None]
