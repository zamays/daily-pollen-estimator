"""Tests for turning Open-Meteo responses into daily values (no network needed)."""

from datetime import date, datetime, timedelta

from pollen import openmeteo


def hours(start, n):
    t0 = datetime.fromisoformat(start)
    return [(t0 + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)]


def test_daily_mean_runs_from_6_utc_to_6_utc():
    times = hours("2024-04-10T00:00", 48)
    values = [100.0 if 6 <= i < 30 else 0.0 for i in range(48)]  # high exactly 10 Apr 06:00 – 11 Apr 05:00
    daily = openmeteo.daily_means_6utc(times, values)
    assert daily[date(2024, 4, 10)] == 100.0
    assert date(2024, 4, 9) not in daily  # only 6 hours of 9 Apr's window
    assert daily[date(2024, 4, 11)] == 0.0  # 11 Apr 06:00–23:00 is 18 hours, enough


def test_days_with_too_few_hours_are_dropped():
    times = hours("2024-04-10T06:00", 24)
    values = [10.0] * 24
    values[:7] = [None] * 7  # 17 hours left < MIN_HOURS
    assert openmeteo.daily_means_6utc(times, values) == {}
    values[0] = 10.0  # 18 hours
    assert openmeteo.daily_means_6utc(times, values) == {date(2024, 4, 10): 10.0}


def test_parse_daily_weather_skips_incomplete_days():
    data = {"daily": {
        "time": ["2024-04-10", "2024-04-11"],
        "temperature_2m_mean": [8.5, 9.0],
        "precipitation_sum": [1.2, None],
        "wind_speed_10m_max": [20.0, 15.0],
        "relative_humidity_2m_mean": [70, 65],
    }}
    out = openmeteo.parse_daily_weather(data)
    assert list(out) == [date(2024, 4, 10)]
    assert out[date(2024, 4, 10)].precip == 1.2
