"""Score pollen forecasts against measured counts.

Every method is scored on exactly the same days: test-year days with a measured count and a
prediction from every method. Scores:
  * **MAE**: mean absolute error in grains/m³.
  * **Log RMSE**: root mean squared error of log(1 + value); treats a 10→20 miss like 100→200.
  * **Level accuracy**: share of days where the predicted MeteoSwiss allergy level (none, low,
    moderate, high, very high) equals the measured level.
  * **High-day recall / precision**: of days measured high or very high, the share the method
    also called high; of days it called high, the share that really were.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from pollen.model import PollenModel, climatology, persistence
from pollen.series import PollenSeries
from pollen.taxa import Taxon
from pollen.weather import WeatherSeries

HIGH_LEVEL = 3

METHOD_LABELS = {
    "cams": "CAMS public forecast",
    "persistence": "Persistence (yesterday's count)",
    "climatology": "Climatology (same dates, past years)",
    "model_weather": "Our model: weather only",
    "model_recent": "Our model: weather + recent counts",
}


@dataclass(frozen=True)
class Score:
    """How well one method matched the measured counts. Ratios are in [0, 1] or None."""

    method: str
    n: int
    mae: float
    log_rmse: float
    bias: float
    level_accuracy: float
    high_recall: float | None
    high_precision: float | None


def score(method: str, taxon: Taxon, measured: list[float], predicted: list[float]) -> Score:
    """Score paired measured/predicted values. Both lists must be the same, non-zero length."""
    if len(measured) != len(predicted) or not measured:
        raise ValueError("need equal-length, non-empty lists")
    n = len(measured)
    mae = sum(abs(p - m) for m, p in zip(measured, predicted)) / n
    log_rmse = math.sqrt(sum((math.log1p(p) - math.log1p(m)) ** 2 for m, p in zip(measured, predicted)) / n)
    bias = sum(p - m for m, p in zip(measured, predicted)) / n
    lm = [taxon.level(m) for m in measured]
    lp = [taxon.level(p) for p in predicted]
    accuracy = sum(a == b for a, b in zip(lm, lp)) / n
    hits = sum(a >= HIGH_LEVEL and b >= HIGH_LEVEL for a, b in zip(lm, lp))
    actual_high = sum(a >= HIGH_LEVEL for a in lm)
    called_high = sum(b >= HIGH_LEVEL for b in lp)
    return Score(
        method=method, n=n, mae=mae, log_rmse=log_rmse, bias=bias, level_accuracy=accuracy,
        high_recall=hits / actual_high if actual_high else None,
        high_precision=hits / called_high if called_high else None,
    )


@dataclass
class Evaluation:
    """Day-by-day predictions and scores for one station, taxon and set of test years."""

    station: str
    taxon: Taxon
    train_years: frozenset[int]
    test_years: frozenset[int]
    days: list[date] = field(default_factory=list)
    measured: list[float] = field(default_factory=list)
    predictions: dict[str, list[float]] = field(default_factory=dict)
    scores: list[Score] = field(default_factory=list)

    def best(self, metric: str = "log_rmse") -> Score:
        """The method with the lowest value of ``metric``."""
        return min(self.scores, key=lambda s: getattr(s, metric))


def fit_models(series: PollenSeries, weather: WeatherSeries, train_years: frozenset[int]) -> dict[str, PollenModel]:
    """Fit both versions of our model on the training years."""
    return {
        "model_weather": PollenModel(series.taxon, use_recent=False).fit(series, weather, train_years),
        "model_recent": PollenModel(series.taxon, use_recent=True).fit(series, weather, train_years),
    }


def predict_all(day: date, series: PollenSeries, weather: WeatherSeries, cams: dict[date, float] | None,
                models: dict[str, PollenModel], train_years: frozenset[int]) -> dict[str, float | None]:
    """Every method's prediction for ``day``. None where a method has no prediction."""
    preds: dict[str, float | None] = {}
    if cams is not None:
        preds["cams"] = cams.get(day)
    preds["persistence"] = persistence(series, day)
    preds["climatology"] = climatology(series, day, train_years)
    for key, model in models.items():
        preds[key] = model.predict(day, series, weather)
    return preds


def evaluate(series: PollenSeries, weather: WeatherSeries, cams: dict[date, float] | None,
             train_years: set[int], test_years: set[int]) -> Evaluation:
    """Fit on ``train_years``, then predict and score every method on ``test_years``.

    ``cams`` is None for taxa the public forecast does not cover.
    """
    train, test = frozenset(train_years), frozenset(test_years)
    if train & test:
        raise ValueError(f"training and test years overlap: {sorted(train & test)}")
    models = fit_models(series, weather, train)
    ev = Evaluation(series.station, series.taxon, train, test)
    for day, count in zip(series.dates, series.counts):
        if day.year not in test:
            continue
        preds = predict_all(day, series, weather, cams, models, train)
        if any(v is None for v in preds.values()):
            continue
        ev.days.append(day)
        ev.measured.append(float(count))
        for key, value in preds.items():
            ev.predictions.setdefault(key, []).append(value)
    if not ev.days:
        raise ValueError("no test days where every method has a prediction")
    ev.scores = [score(k, series.taxon, ev.measured, v) for k, v in ev.predictions.items()]
    return ev
