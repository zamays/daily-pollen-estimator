"""Daily weather and growing degree days (accumulated warmth since January 1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class WeatherDay:
    """Daily weather at one place.

    Units: mean temperature °C, precipitation mm, maximum wind km/h, mean humidity %.
    """

    tmean: float
    precip: float
    wind_max: float
    humidity: float


class WeatherSeries:
    """Daily weather for one location, keyed by date.

    Invariants: every value is a ``WeatherDay``; growing degree days (GDD) restart at 0 on
    January 1, never decrease within a year, and a missing day adds 0. GDD are only
    correct when the series starts on a January 1 (all fetchers here do).
    """

    def __init__(self, days: dict[date, WeatherDay]):
        self.days = dict(days)
        self._gdd_cache: dict[float, dict[date, float]] = {}

    def __len__(self) -> int:
        return len(self.days)

    def get(self, day: date) -> WeatherDay | None:
        return self.days.get(day)

    def gdd(self, day: date, base: float) -> float | None:
        """Growing degree days from Jan 1 to ``day`` inclusive: sum of max(0, tmean - base).

        Computed once per base for all days (a running prefix sum), then O(1) per lookup.
        Returns None if ``day`` has no weather.
        """
        if day not in self.days:
            return None
        if base not in self._gdd_cache:
            self._gdd_cache[base] = self._cumulative(base)
        return self._gdd_cache[base][day]

    def _cumulative(self, base: float) -> dict[date, float]:
        out: dict[date, float] = {}
        if not self.days:
            return out
        first, last = min(self.days), max(self.days)
        running, day = 0.0, first
        while day <= last:
            if day.month == 1 and day.day == 1:
                running = 0.0
            w = self.days.get(day)
            if w is not None:
                running += max(0.0, w.tmean - base)
                out[day] = running
            day += timedelta(days=1)
        return out
