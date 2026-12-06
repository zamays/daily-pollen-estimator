"""Tests for MeteoSwiss CSV parsing (no network needed)."""

from datetime import date

import pytest

from pollen import meteoswiss
from pollen.taxa import Taxon

DAILY = (
    "station_abbr;reference_timestamp;kaalnud0;kabetud0;kacoryd0;kafagud0;kafraxd0;kaquerd0;khpoacd0;"
    "kaalnud1;kabetud1;kacoryd1;kafagud1;kafraxd1;kaquerd1;khpoacd1\n"
    "PBE;05.04.2024 00:00;3;1296;0;0;12;0;0;;;;;;;\n"
    "PBE;06.04.2024 00:00;;1547;0;0;20;0;1;;;;;;;\n"
)

STATIONS = (
    "station_abbr;station_name;station_canton;station_wigos_id;station_type_de;station_type_fr;"
    "station_type_it;station_type_en;station_dataowner;station_data_since;station_height_masl;"
    "station_height_barometer_masl;station_coordinates_lv95_east;station_coordinates_lv95_north;"
    "station_coordinates_wgs84_lat;station_coordinates_wgs84_lon\n"
    "PBE;Bern;BE;;x;x;x;x;MeteoSchweiz;01.01.1990;546.0;;2598936.0;1199918.0;46.950342;7.424661\n"
)


def test_parse_daily_reads_day_month_year_order():
    out = meteoswiss.parse_daily(DAILY)
    assert out[Taxon.BIRCH][0].day == date(2024, 4, 5)  # not May 4th
    assert [r.count for r in out[Taxon.BIRCH]] == [1296, 1547]


def test_parse_daily_skips_blank_cells():
    out = meteoswiss.parse_daily(DAILY)
    assert [r.day for r in out[Taxon.ALDER]] == [date(2024, 4, 5)]


def test_parse_stations():
    (s,) = meteoswiss.parse_stations(STATIONS)
    assert (s.code, s.name, s.since) == ("PBE", "Bern", date(1990, 1, 1))
    assert s.lat == pytest.approx(46.950342)


def test_taxon_from_name():
    assert Taxon.from_name(" Birch ") is Taxon.BIRCH
    with pytest.raises(ValueError, match="Unknown taxon"):
        Taxon.from_name("ragweed")
