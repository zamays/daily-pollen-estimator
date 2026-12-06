"""Command-line interface: six ways to explore the data.

    python -m pollen stations                       list monitoring stations
    python -m pollen load --station PBE             load a station, print record counts
    python -m pollen top --taxon birch --year 2024  worst days of a year (min-heap top-k)
    python -m pollen season --taxon birch           season start/peak/end per year (prefix-sum binary search)
    python -m pollen evaluate --taxon birch         score the public forecast, baselines and our model
    python -m pollen forecast --station PBE         our estimate for today and the next 3 days
"""

from __future__ import annotations

import argparse
from datetime import date

from pollen import meteoswiss, pipeline
from pollen.evaluate import METHOD_LABELS
from pollen.season import all_seasons
from pollen.taxa import LEVEL_NAMES, Taxon


def _pct(x: float | None) -> str:
    return "  n/a" if x is None else f"{x:5.0%}"


def cmd_stations(_args: argparse.Namespace) -> None:
    for s in meteoswiss.load_stations():
        print(f"{s.code}  {s.name:<20} lat={s.lat:8.4f} lon={s.lon:8.4f}  since {s.since}")


def cmd_load(args: argparse.Namespace) -> None:
    series = meteoswiss.load_station_daily(args.station, refresh=args.refresh)
    total = sum(len(s) for s in series.values())
    print(f"Station {args.station.upper()}: {total:,} daily records across {len(series)} pollen types")
    for taxon, s in series.items():
        if len(s):
            print(f"  {taxon.label:<6} {len(s):>6,} days  {s.dates[0]} to {s.dates[-1]}")


def cmd_top(args: argparse.Namespace) -> None:
    taxon = Taxon.from_name(args.taxon)
    s = pipeline.load_series(args.station, taxon)
    start, end = date(args.year, 1, 1), date(args.year, 12, 31)
    print(f"{taxon.label} at {args.station.upper()} in {args.year}: "
          f"season total {s.range_total(start, end):,} grains/m³ summed over days")
    for rank, d in enumerate(s.top_days(args.k, start, end), 1):
        print(f"  {rank}. {d.day}  {d.count:>6,} grains/m³  ({LEVEL_NAMES[taxon.level(d.count)]})")


def cmd_season(args: argparse.Namespace) -> None:
    taxon = Taxon.from_name(args.taxon)
    seasons = all_seasons(pipeline.load_series(args.station, taxon))
    if args.since:
        seasons = [s for s in seasons if s.year >= args.since]
    print(f"{taxon.label} seasons at {args.station.upper()} (start = 5% of the year's pollen, end = 95%)")
    print(f"  {'year':<5} {'start':<6} {'peak':<6} {'end':<6} {'days':>4} {'peak count':>10} {'total':>8}")
    for s in seasons:
        print(f"  {s.year:<5} {s.start:%m-%d}  {s.peak_day:%m-%d}  {s.end:%m-%d}  {s.length_days:>4} "
              f"{s.peak_count:>10,} {s.total:>8,}")


def cmd_evaluate(args: argparse.Namespace) -> None:
    taxon = Taxon.from_name(args.taxon)
    train = set(range(args.train_from, args.train_to + 1))
    test = set(range(args.test_from, args.test_to + 1))
    ev = pipeline.run_evaluation(args.station, taxon, train, test)
    print(f"{taxon.label} at {ev.station}: trained on {min(train)}–{max(train)}, "
          f"tested on {min(test)}–{max(test)} ({len(ev.days)} days, same days for every method)")
    print(f"  {'method':<38} {'MAE':>6} {'logRMSE':>8} {'bias':>7} {'level ok':>8} {'high recall':>11} {'high precision':>14}")
    for s in sorted(ev.scores, key=lambda s: s.log_rmse):
        print(f"  {METHOD_LABELS[s.method]:<38} {s.mae:6.1f} {s.log_rmse:8.2f} {s.bias:7.1f} "
              f"{s.level_accuracy:8.0%} {_pct(s.high_recall):>11} {_pct(s.high_precision):>14}")
    print("  MAE and bias in grains/m³; lower logRMSE is better; 'high' = MeteoSwiss high or very high.")


def cmd_forecast(args: argparse.Namespace) -> None:
    rows = pipeline.forecast_next_days(args.station, days=args.days)
    print(f"Estimated daily mean pollen at {args.station.upper()} (our model, weather forecast + latest counts)")
    for day in sorted({r["day"] for r in rows}):
        cells = [f"{r['taxon']} {r['estimate']:.0f} ({LEVEL_NAMES[r['level']]})" for r in rows if r["day"] == day]
        print(f"  {day}: " + ", ".join(cells))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pollen", description="How good are pollen forecasts?")
    sub = p.add_subparsers(dest="command", required=True)
    taxa = [t.label for t in Taxon]

    sub.add_parser("stations", help="list monitoring stations").set_defaults(func=cmd_stations)

    load = sub.add_parser("load", help="load a station's daily counts and print record counts")
    load.add_argument("--station", default="PBE", help="station code, e.g. PBE (Bern)")
    load.add_argument("--refresh", action="store_true", help="re-download the current-year file")
    load.set_defaults(func=cmd_load)

    top = sub.add_parser("top", help="worst pollen days for a taxon in one year")
    top.add_argument("--station", default="PBE")
    top.add_argument("--taxon", default="birch", choices=taxa)
    top.add_argument("--year", type=int, default=2025)
    top.add_argument("-k", type=int, default=5)
    top.set_defaults(func=cmd_top)

    season = sub.add_parser("season", help="season start, peak and end for every year")
    season.add_argument("--station", default="PBE")
    season.add_argument("--taxon", default="birch", choices=taxa)
    season.add_argument("--since", type=int, default=None, help="only show years from this one on")
    season.set_defaults(func=cmd_season)

    ev = sub.add_parser("evaluate", help="score the public forecast, baselines and our model")
    ev.add_argument("--station", default="PBE")
    ev.add_argument("--taxon", default="birch", choices=taxa)
    ev.add_argument("--train-from", type=int, default=2005)
    ev.add_argument("--train-to", type=int, default=2022)
    ev.add_argument("--test-from", type=int, default=2023)
    ev.add_argument("--test-to", type=int, default=2025)
    ev.set_defaults(func=cmd_evaluate)

    fc = sub.add_parser("forecast", help="our estimate for today and the next few days")
    fc.add_argument("--station", default="PBE")
    fc.add_argument("--days", type=int, default=3)
    fc.set_defaults(func=cmd_forecast)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (ValueError, RuntimeError) as err:
        raise SystemExit(f"error: {err}") from None


if __name__ == "__main__":
    main()
