# SPEC: How Good Are Pollen Forecasts?

*Draft at check-in (December 2026). Sections marked **planned** describe code not written yet;
they will be updated to match the final code.*

## 1. What the system claims to do

For a chosen Swiss monitoring station, pollen type and date range, the system:

1. Loads **measured** daily pollen counts (MeteoSwiss).
2. Loads the **public forecast** for the same place and days (CAMS, via Open-Meteo). **Planned.**
3. Builds its **own forecast** from weather (temperature, accumulated warmth since January 1,
   rain, wind) and the station's history. **Planned.**
4. Reports how close each forecast is to the measured counts: error in grains/m³, and how often
   it gets the allergy level (low / moderate / high / very high) right. **Planned.**

**Inputs:** station code (e.g. `PBE` for Bern), pollen type (alder, birch, grass for the forecast
comparison; 7 types for measured data), year or date range.
**Outputs:** text tables in the terminal: record counts, season totals, worst days, and
forecast scores.

## 2. Data contract

### MeteoSwiss measured pollen (implemented)
- **Where from:** `https://data.geo.admin.ch/ch.meteoschweiz.ogd-pollen/<station>/ogd-pollen_<station>_d_{historical,recent}.csv`
  and `ogd-pollen_meta_stations.csv`. Free to use with attribution.
- **Fields used:** `reference_timestamp`, and the daily-mean columns (6 UTC to 6 UTC the next
  day): `kaalnud0` alder, `kabetud0` birch, `kacoryd0` hazel, `kafagud0` beech, `kafraxd0` ash,
  `kaquerd0` oak, `khpoacd0` grass. Station list: code, name, latitude, longitude, start date.
- **Cleaning:** files are Latin-1 encoded and `;` separated. Dates are `dd.mm.yyyy HH:MM`
  (day first). Blank cells are treated as **not measured** and dropped, never as zero. When the
  historical and current-year files overlap, the current-year value wins.
- **Assumptions:** at most one row per station per day; counts are non-negative integers
  (grains/m³). Through 2022 the counts were manual and cover roughly February to September
  (about 230–270 days a year at Bern); October to January days are mostly absent. Since
  1 January 2023 the network uses automatic counters and covers almost every day (about
  340–360 days a year), so values before and after 2023 may not be directly comparable.

### CAMS forecast via Open-Meteo (planned)
- **Where from:** `https://air-quality-api.open-meteo.com/v1/air-quality` with the station's
  latitude and longitude, `hourly=alder_pollen,birch_pollen,grass_pollen`, 2023–2025.
- **Cleaning:** hourly values are averaged over 6 UTC to 6 UTC to match MeteoSwiss's daily mean.
- **Assumptions:** the archive holds what CAMS issued for each hour, not a forecast made days
  ahead; this is the best case for the public forecast.

### Open-Meteo historical weather (planned)
- **Where from:** `https://archive-api.open-meteo.com/v1/archive`, daily mean temperature,
  rain, maximum wind and mean humidity at the station's location.

## 3. DS&A decision

**Chosen:** `PollenSeries` stores one station's counts for one pollen type as a **sorted array
of dates with a prefix-sum array**, plus a **size-k min-heap** for "worst days" queries.

**Alternative considered:** a plain dictionary from date to count, scanning every day for range
totals and sorting every day for the worst days.

**Why it matters:** the model and evaluation ask for totals over many windows. Examples are
pollen so far this season, last 7 days, and season totals for every year. A single station has
about 10,000 measured days per pollen type, and every day of a 3-year evaluation needs several
window totals. With a scan that is millions of additions. With prefix sums each total costs two
binary searches. Sorted dates also make the "missing day" check exact: a day is either in the
array or absent, never silently zero.

| Operation | Sorted array + prefix sums + heap (chosen) | Dict + scan / full sort (alternative) |
|---|---|---|
| Build | O(n log n) sort, O(n) prefix | O(n) |
| Count on one day | O(log n) | O(1) |
| Total over a date range | O(log n) | O(n) |
| Top k days in a range of m days | O(m log k) | O(m log m) |

## 4. Falsification line

For every date range, `PollenSeries.range_total(start, end)` must equal the brute-force sum of
measured counts with `start <= day <= end`. Any single mismatch on random data, as checked by
`tests/test_series.py::test_range_total_matches_brute_force_on_random_data`, shows the system
does not meet this spec.
*(The final spec will add a falsification line for the forecast evaluation.)*
