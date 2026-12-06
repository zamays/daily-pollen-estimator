"""Tests for our model, the baselines and the scoring, including the falsification test."""

import math
from datetime import date, timedelta

import pytest

from pollen.evaluate import evaluate, score
from pollen.model import ThermalCurve, PollenModel, climatology, persistence
from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon

TRAIN = {2000, 2001, 2002}
TEST = {2003}


# ---------- falsification line (SPEC.md section 4) ----------

def test_no_prediction_uses_counts_from_the_day_it_predicts_or_later(synth):
    """SPEC falsification line: changing measured counts on or after day d must not change
    any method's prediction for day d. A plausible broken implementation, such as a recent
    window that ends on d instead of d-1, or persistence that reads day d, fails here."""
    series, weather = synth
    base = evaluate(series, weather, None, TRAIN, TEST)
    for d in [date(2003, 3, 20), date(2003, 4, 15), date(2003, 5, 10), date(2003, 7, 1)]:
        tampered = PollenSeries(series.station, series.taxon, [
            DailyCount(day, c * 10 + 7 if day >= d else c) for day, c in zip(series.dates, series.counts)
        ])
        other = evaluate(tampered, weather, None, TRAIN, TEST)
        i = base.days.index(d)
        assert other.days[i] == d
        for method in base.predictions:
            assert other.predictions[method][i] == pytest.approx(base.predictions[method][i]), method


def test_training_and_test_years_must_not_overlap(synth):
    series, weather = synth
    with pytest.raises(ValueError, match="overlap"):
        evaluate(series, weather, None, {2001, 2002}, {2002, 2003})


# ---------- model ----------

def test_thermal_curve_lookup_uses_last_bin_at_or_below():
    curve = ThermalCurve([0, 10, 20, 30], [1.0, 2.0, 3.0, 4.0], n_bins=4)
    assert curve.edges == [0, 10, 20, 30]
    assert curve.value(-5) == 1.0
    assert curve.value(10) == 2.0
    assert curve.value(19.9) == 2.0
    assert curve.value(1000) == 4.0


def test_thermal_curve_merges_bins_with_equal_edges():
    curve = ThermalCurve([0, 0, 0, 0, 5, 5], [0, 0, 2, 2, 4, 4], n_bins=3)
    assert curve.edges == sorted(set(curve.edges))
    assert curve.value(0) == 1.0 and curve.value(5) == 4.0


def test_model_learns_the_season_better_than_a_flat_guess(synth):
    series, weather = synth
    model = PollenModel(Taxon.BIRCH, use_recent=False).fit(series, weather, TRAIN)
    assert len(model.weights) == len(model.feature_names)
    test_days = [(d, c) for d, c in zip(series.dates, series.counts) if d.year == 2003]
    err_model = sum(abs(math.log1p(model.predict(d, series, weather)) - math.log1p(c)) for d, c in test_days)
    mean_log = sum(math.log1p(c) for d, c in zip(series.dates, series.counts) if d.year in TRAIN) / len(series)
    err_flat = sum(abs(mean_log - math.log1p(c)) for _, c in test_days)
    assert err_model < 0.6 * err_flat
    assert all(model.predict(d, series, weather) >= 0 for d, _ in test_days)


def test_rain_lowers_the_prediction(synth):
    series, weather = synth
    model = PollenModel(Taxon.BIRCH, use_recent=False).fit(series, weather, TRAIN)
    rain_weight = model.weights[model.feature_names.index("log_rain")]
    assert rain_weight < 0  # the synthetic data divides pollen by (1 + rain)


def test_predict_before_fit_raises(synth):
    series, weather = synth
    with pytest.raises(RuntimeError):
        PollenModel(Taxon.BIRCH).predict(date(2003, 4, 1), series, weather)


# ---------- baselines ----------

def test_persistence_is_yesterdays_count():
    s = PollenSeries("T", Taxon.BIRCH, [DailyCount(date(2024, 4, 1), 40), DailyCount(date(2024, 4, 2), 90)])
    assert persistence(s, date(2024, 4, 2)) == 40
    assert persistence(s, date(2024, 4, 1)) is None


def test_climatology_averages_the_same_dates_in_other_years():
    recs = []
    for year, level in [(2020, 10), (2021, 30), (2022, 1000)]:
        recs += [DailyCount(date(year, 4, 1) + timedelta(days=i), level) for i in range(-5, 6)]
    s = PollenSeries("T", Taxon.BIRCH, recs)
    assert climatology(s, date(2023, 4, 1), {2020, 2021}) == 20
    assert climatology(s, date(2023, 8, 1), {2020, 2021}) is None


def test_climatology_handles_29_february():
    s = PollenSeries("T", Taxon.HAZEL, [DailyCount(date(2023, 2, 28), 12)])
    assert climatology(s, date(2024, 2, 29), {2023}, window=0) == 12


# ---------- scoring ----------

def test_score_metrics_by_hand():
    measured = [0, 50, 400, 100]
    predicted = [0, 50, 100, 400]
    s = score("x", Taxon.BIRCH, measured, predicted)
    assert s.n == 4
    assert s.mae == (0 + 0 + 300 + 300) / 4
    assert s.bias == 0
    assert s.level_accuracy == 0.5  # days 3 and 4 swap very high (≥300) and high (70–299)
    assert s.high_recall == 1.0 and s.high_precision == 1.0
    assert s.log_rmse == pytest.approx(math.sqrt(2 * (math.log(401) - math.log(101)) ** 2 / 4))


def test_score_high_day_ratios_can_be_undefined():
    s = score("x", Taxon.BIRCH, [0, 5], [0, 5])
    assert s.high_recall is None and s.high_precision is None and s.level_accuracy == 1.0


def test_all_methods_are_scored_on_the_same_days(synth):
    series, weather = synth
    cams = {d: 1.0 for d in series.dates if d.year == 2003 and d.month in (4, 5)}
    ev = evaluate(series, weather, cams, TRAIN, TEST)
    assert all(d in cams for d in ev.days)
    assert {s.n for s in ev.scores} == {len(ev.days)}
    assert set(ev.predictions) == {"cams", "persistence", "climatology", "model_weather", "model_recent"}
