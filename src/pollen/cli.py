"""Command-line interface.

Examples:
    python -m pollen stations
    python -m pollen load --station PBE
    python -m pollen top --station PBE --taxon birch --year 2024 -k 5
"""

from __future__ import annotations

import argparse
from datetime import date

from pollen import meteoswiss
from pollen.taxa import Taxon


def cmd_stations(_args: argparse.Namespace) -> None:
    for s in meteoswiss.load_stations():
        print(f"{s.code}  {s.name:<20} lat={s.lat:8.4f} lon={s.lon:8.4f}  since {s.since}")


def cmd_load(args: argparse.Namespace) -> None:
    series = meteoswiss.load_station_daily(args.station, refresh=args.refresh)
    total = sum(len(s) for s in series.values())
    print(f"Station {args.station.upper()}: {total:,} daily records across {len(series)} pollen types")
    for taxon, s in series.items():
        if len(s):
            print(f"  {taxon.name.lower():<6} {len(s):>6,} days  {s.dates[0]} to {s.dates[-1]}")


def cmd_top(args: argparse.Namespace) -> None:
    taxon = Taxon.from_name(args.taxon)
    s = meteoswiss.load_station_daily(args.station)[taxon]
    start, end = date(args.year, 1, 1), date(args.year, 12, 31)
    print(f"{taxon.name.lower()} at {args.station.upper()} in {args.year}: "
          f"season total {s.range_total(start, end):,} grains/m3·day")
    for rank, d in enumerate(s.top_days(args.k, start, end), 1):
        print(f"  {rank}. {d.day}  {d.count:,} grains/m3")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pollen", description="Explore measured pollen counts.")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("stations", help="list monitoring stations").set_defaults(func=cmd_stations)

    load = sub.add_parser("load", help="load a station's daily counts and print record counts")
    load.add_argument("--station", default="PBE", help="station code, e.g. PBE (Bern)")
    load.add_argument("--refresh", action="store_true", help="re-download the current-year file")
    load.set_defaults(func=cmd_load)

    top = sub.add_parser("top", help="worst pollen days for a taxon in one year")
    top.add_argument("--station", default="PBE")
    top.add_argument("--taxon", default="birch")
    top.add_argument("--year", type=int, default=date.today().year - 1)
    top.add_argument("-k", type=int, default=5)
    top.set_defaults(func=cmd_top)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
