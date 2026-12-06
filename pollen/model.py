"""Our own pollen forecast, driven by weather, plus two simple baselines.

The model predicts log(1 + daily pollen) as a linear combination of:
  * a **thermal-time curve**: the typical pollen level for the amount of warmth accumulated
    since January 1 (growing degree days), learned from the training years. Plants flower
    after enough warmth, so this tracks early and late seasons better than the calendar.
  * today's **rain** (washes pollen out of the air), **maximum wind** (spreads it) and
    **humidity**.
  * optionally, the **recent measured level**: mean count over the previous 3 days.

At forecast time the weather would come from a weather forecast. For past days we use the
observed (reanalysis) weather as a stand-in, so scores are a best case for the weather inputs.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from datetime import date, timedelta

import numpy as np

from pollen.series import PollenSeries
from pollen.taxa import Taxon
from pollen.weather import WeatherSeries

RECENT_DAYS = 3
N_BINS = 40


class ThermalCurve:
    """Typical log(1 + pollen) as a step function of growing degree days (GDD).

    Training days are sorted by GDD and split into up to ``n_bins`` groups of equal size;
    each group's mean log level is its value.

    Invariants: ``edges`` is strictly increasing, ``len(values) == len(edges)``, and a lookup
    returns the value of the last bin whose edge is <= the GDD (binary search, O(log bins)).
    GDD below the first edge use the first bin.
    """

    def __init__(self, gdds: list[float], log_levels: list[float], n_bins: int = N_BINS):
        if not gdds or len(gdds) != len(log_levels):
            raise ValueError("need equal-length, non-empty GDD and level lists")
        pairs = sorted(zip(gdds, log_levels))
        size = max(1, math.ceil(len(pairs) / n_bins))
        self.edges: list[float] = []
        self.values: list[float] = []
        sums: list[float] = []
        counts: list[int] = []
        for i in range(0, len(pairs), size):
            chunk = pairs[i:i + size]
            edge = chunk[0][0]
            if self.edges and edge <= self.edges[-1]:  # same GDD as last edge: merge into it
                sums[-1] += sum(v for _, v in chunk)
                counts[-1] += len(chunk)
            else:
                self.edges.append(edge)
                sums.append(sum(v for _, v in chunk))
                counts.append(len(chunk))
        self.values = [s / c for s, c in zip(sums, counts)]

    def value(self, gdd: float) -> float:
        i = bisect_right(self.edges, gdd) - 1
        return self.values[max(i, 0)]


class PollenModel:
    """Weather-driven daily pollen forecast for one station and taxon.

    Invariants:
      * The model never reads a measured count on or after the day it predicts: features
        for day d use counts from d-3 to d-1 only, and the curve and weights come from
        ``train_years``.
      * After ``fit``, ``weights`` holds one finite number per feature and ``train_years``
        is non-empty.
      * Predictions are never negative.
    """

    def __init__(self, taxon: Taxon, use_recent: bool = True):
        self.taxon = taxon
        self.use_recent = use_recent
        self.curve: ThermalCurve | None = None
        self.weights: np.ndarray | None = None
        self.train_years: frozenset[int] = frozenset()

    @property
    def feature_names(self) -> list[str]:
        names = ["intercept", "thermal_curve", "log_rain", "wind_max_10kmh", "humidity_frac"]
        return names + (["log_recent_mean"] if self.use_recent else [])

    def features(self, day: date, series: PollenSeries, weather: WeatherSeries) -> list[float] | None:
        """Feature row for ``day``, or None if the day has no weather."""
        if self.curve is None:
            raise RuntimeError("fit the model first")
        w = weather.get(day)
        g = weather.gdd(day, self.taxon.gdd_base)
        if w is None or g is None:
            return None
        curve = self.curve.value(g)
        row = [1.0, curve, math.log1p(w.precip), w.wind_max / 10.0, w.humidity / 100.0]
        if self.use_recent:
            recent = series.range_mean(day - timedelta(days=RECENT_DAYS), day - timedelta(days=1))
            row.append(math.log1p(recent) if recent is not None else curve)
        return row

    def fit(self, series: PollenSeries, weather: WeatherSeries, years: set[int] | frozenset[int]) -> "PollenModel":
        """Learn the thermal curve and weights from measured days in ``years``."""
        if not years:
            raise ValueError("need at least one training year")
        days = [(d, c) for d, c in zip(series.dates, series.counts)
                if d.year in years and weather.get(d) is not None]
        if len(days) < 30:
            raise ValueError(f"only {len(days)} training days with weather; need at least 30")
        gdds = [weather.gdd(d, self.taxon.gdd_base) for d, _ in days]
        self.curve = ThermalCurve(gdds, [math.log1p(c) for _, c in days])
        X = np.array([self.features(d, series, weather) for d, _ in days])
        y = np.array([math.log1p(c) for _, c in days])
        self.weights, *_ = np.linalg.lstsq(X, y, rcond=None)
        if not np.all(np.isfinite(self.weights)):
            raise ValueError("model weights are not finite")
        self.train_years = frozenset(years)
        return self

    def predict(self, day: date, series: PollenSeries, weather: WeatherSeries) -> float | None:
        """Predicted daily mean pollen (grains/m³) for ``day``, or None without weather."""
        if self.weights is None:
            raise RuntimeError("fit the model first")
        row = self.features(day, series, weather)
        if row is None:
            return None
        return max(0.0, math.expm1(float(np.dot(self.weights, row))))


def persistence(series: PollenSeries, day: date) -> float | None:
    """Baseline: tomorrow looks like today. Yesterday's measured count, or None."""
    return series.get(day - timedelta(days=1))


def climatology(series: PollenSeries, day: date, years: set[int] | frozenset[int], window: int = 3) -> float | None:
    """Baseline: the mean count on the same calendar dates (± ``window`` days) in ``years``.

    Each year's window is one O(log n) prefix-sum query. Returns None if no day was measured.
    """
    total = count = 0
    for y in years:
        try:
            centre = day.replace(year=y)
        except ValueError:  # 29 February in a non-leap year
            centre = date(y, 2, 28)
        a, b = centre - timedelta(days=window), centre + timedelta(days=window)
        total += series.range_total(a, b)
        count += series.range_count(a, b)
    return total / count if count else None
