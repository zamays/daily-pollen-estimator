"""Fetch, cache and parse MeteoSwiss open pollen data (measured daily counts).

Source: https://opendatadocs.meteoswiss.ch/a-data-groundbased/a7-pollen-stations
License: free to use with attribution ("Source: MeteoSwiss").

Files are downloaded once into ``data/raw/meteoswiss/`` and read from there afterwards.
"""

from __future__ import annotations

import csv
import io
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import requests

from pollen.series import DailyCount, PollenSeries
from pollen.taxa import Taxon

BASE_URL = "https://data.geo.admin.ch/ch.meteoschweiz.ogd-pollen"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = PROJECT_ROOT / "data" / "raw" / "meteoswiss"
ENCODING = "latin-1"  # MeteoSwiss CSVs are Latin-1 encoded and semicolon separated.


@dataclass(frozen=True)
class Station:
    """A MeteoSwiss pollen monitoring station."""

    code: str
    name: str
    lat: float
    lon: float
    since: date


def _download(url: str, dest: Path, refresh: bool = False, max_age_hours: float | None = None) -> Path:
    """Download ``url`` to ``dest`` unless a cached copy exists and is fresh enough.

    ``max_age_hours`` re-downloads a cached file older than that (None means never expires).
    """
    fresh = dest.exists() and (
        max_age_hours is None or time.time() - dest.stat().st_mtime < max_age_hours * 3600
    )
    if fresh and not refresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def _parse_date(text: str) -> date:
    """Parse MeteoSwiss timestamps like ``'01.02.1990 00:00'`` (day.month.year)."""
    return datetime.strptime(text.strip(), "%d.%m.%Y %H:%M").date()


def parse_stations(text: str) -> list[Station]:
    """Parse the station metadata CSV text."""
    rows = csv.DictReader(io.StringIO(text), delimiter=";")
    return [
        Station(
            code=r["station_abbr"],
            name=r["station_name"],
            lat=float(r["station_coordinates_wgs84_lat"]),
            lon=float(r["station_coordinates_wgs84_lon"]),
            since=datetime.strptime(r["station_data_since"], "%d.%m.%Y").date(),
        )
        for r in rows
    ]


def load_stations(refresh: bool = False) -> list[Station]:
    """Return all MeteoSwiss pollen stations."""
    path = _download(f"{BASE_URL}/ogd-pollen_meta_stations.csv", CACHE_DIR / "stations.csv", refresh)
    return parse_stations(path.read_text(encoding=ENCODING))


def parse_daily(text: str) -> dict[Taxon, list[DailyCount]]:
    """Parse a daily station CSV into counts per taxon.

    Blank cells mean "not measured" and are skipped rather than treated as zero.
    """
    out: dict[Taxon, list[DailyCount]] = {t: [] for t in Taxon}
    for row in csv.DictReader(io.StringIO(text), delimiter=";"):
        day = _parse_date(row["reference_timestamp"])
        for taxon in Taxon:
            cell = (row.get(taxon.value) or "").strip()
            if cell:
                out[taxon].append(DailyCount(day, int(float(cell))))
    return out


def find_station(code: str) -> Station:
    """Look up one station by its code (case-insensitive), e.g. ``"PBE"`` for Bern."""
    code = code.strip().upper()
    for s in load_stations():
        if s.code == code:
            return s
    valid = ", ".join(s.code for s in load_stations())
    raise ValueError(f"Unknown station {code!r}. Choose one of: {valid}")


def load_station_daily(code: str, refresh: bool = False) -> dict[Taxon, PollenSeries]:
    """Load every measured day (historical file plus the current year) for one station.

    The current-year file is updated daily by MeteoSwiss, so a cached copy older than
    12 hours is re-downloaded; ``refresh`` forces that download.
    """
    code = code.strip().lower()
    merged: dict[Taxon, dict[date, int]] = {t: {} for t in Taxon}
    for part in ("historical", "recent"):
        name = f"ogd-pollen_{code}_d_{part}.csv"
        recent = part == "recent"
        path = _download(f"{BASE_URL}/{code}/{name}", CACHE_DIR / name,
                         refresh=refresh and recent, max_age_hours=12 if recent else None)
        for taxon, recs in parse_daily(path.read_text(encoding=ENCODING)).items():
            for rec in recs:
                merged[taxon][rec.day] = rec.count  # recent overrides historical on overlap
    return {
        t: PollenSeries(code.upper(), t, (DailyCount(d, c) for d, c in days.items()))
        for t, days in merged.items()
    }
