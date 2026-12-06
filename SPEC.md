# SPEC: How Good Are Pollen Forecasts?

## 1. What the system claims to do

People with pollen allergies plan their days around pollen forecasts. This system checks
how often those forecasts are right, and whether a simple weather-driven model does better.

For a Swiss pollen monitoring station and a pollen type, it:

1. Loads **measured** daily pollen counts (MeteoSwiss, 1969–1993 onward depending on station).
2. Loads the **CAMS public pollen forecast** for the same place and days (alder, birch and grass, 2023 onward).
3. Fits **our own model** on past years: the typical pollen level for the warmth accumulated
   since January 1 (growing degree days), adjusted for rain, wind and humidity, and optionally
   for the counts measured over the previous 3 days.
4. Predicts every test day with five methods: CAMS, our model (weather only), our model
   (weather + recent counts), and two baselines, persistence (yesterday's count) and
   climatology (the average on the same dates in the training years).
5. Scores every method **on exactly the same days** against the measured counts.

It also lets you explore the measured data: a year's daily counts, totals and worst days,
the start, peak and end of every season, and an estimate for the next few days from the live
weather forecast.

**Inputs:** station code (e.g. `PBE` Bern), pollen type (alder, birch, hazel, beech, ash,
oak, grass), year, number of worst days *k*, training and test years.

**Outputs** (terminal tables via `python -m pollen …`, or the Streamlit app):
- record counts per pollen type
- year totals and the *k* worst days, with their MeteoSwiss allergy level
- season start, peak and end dates per year
- a scorecard per method: mean absolute error (MAE), log RMSE, bias, share of days with the
  right allergy level, and high-day recall and precision
- next-days estimates per pollen type

## 2. Data contract

### MeteoSwiss measured pollen
- **Where from:** `https://data.geo.admin.ch/ch.meteoschweiz.ogd-pollen/<station>/ogd-pollen_<station>_d_{historical,recent}.csv`
  and `…/ogd-pollen_meta_stations.csv`. Open data, free to use with attribution ("Source: MeteoSwiss").
- **Fields used:** `reference_timestamp`, and the daily-mean columns measured 6 UTC to 6 UTC
  the next day: `kaalnud0` alder, `kabetud0` birch, `kacoryd0` hazel, `kafagud0` beech,
  `kafraxd0` ash, `kaquerd0` oak, `khpoacd0` grass. From the station list: code, name,
  WGS84 latitude and longitude, data start date.
- **Cleaning and transforms:** files are Latin-1 encoded and `;` separated. Dates are
  `dd.mm.yyyy HH:MM` (day first). Blank cells mean **not measured** and are dropped, never
  stored as zero. Where the historical and current-year files overlap, the current-year value
  wins. The current-year file is re-downloaded when the cached copy is older than 12 hours.
- **Assumptions:** at most one row per station per day (enforced by `PollenSeries`). Counts are
  non-negative integers in grains/m³. Through 2022, counting was manual and covered roughly
  February to September (about 230–270 days a year at Bern). Since 1 January 2023, automatic
  counters cover almost every day (about 340–360). Values before and after 2023 may differ in
  scale, and the model trains on the manual years and is tested on the automatic ones.
  Payerne (`PPY`, from 2018) and Sion (`PSN`, from December 2022) are too new for the default
  training years.

### CAMS public pollen forecast (via the Open-Meteo Air Quality API)
- **Where from:** `https://air-quality-api.open-meteo.com/v1/air-quality` at the station's
  latitude and longitude, `hourly=alder_pollen|birch_pollen|grass_pollen`, `timezone=UTC`. Free,
  no key. CAMS European air quality ensemble, CC BY 4.0. The archive starts on 1 January 2023.
- **Fields used:** `hourly.time` and the one pollen variable, in grains/m³.
- **Transforms:** hourly values are averaged over 06:00 UTC to 05:59 UTC the next day, matching
  MeteoSwiss's daily mean. Hours with no value (`null`, which CAMS returns for some hours) are
  skipped. A day with fewer than 18 of its 24 hours is dropped.
- **Assumptions:** the archive holds the shortest-range CAMS forecast for each hour, not a
  forecast issued days earlier, so this is a best case for CAMS. The 10 km model grid cell
  stands in for the station's location.

### Weather (Open-Meteo Historical Weather API and Forecast API)
- **Where from:** `https://archive-api.open-meteo.com/v1/archive` (ERA5 reanalysis) for past
  years, and `https://api.open-meteo.com/v1/forecast` for the last week and the coming days.
  Free, no key.
- **Fields used:** daily `temperature_2m_mean` (°C), `precipitation_sum` (mm),
  `wind_speed_10m_max` (km/h), `relative_humidity_2m_mean` (%).
- **Transforms:** days with any missing field are dropped. Growing degree days are
  sum(max(0, mean temperature − base)) from January 1, with base 0 °C for alder and hazel and
  5 °C for the others. Rain enters the model as log(1 + mm).
- **Assumptions:** each request starts on a January 1, so the degree-day sums are complete.
  For past test days, observed weather stands in for what the weather forecast would have
  said, so our model's scores are a best case for its weather inputs.

All downloads are cached under `data/raw/` (git-ignored). Past-date responses never change,
so they are read from the cache after the first run.

## 3. DS&A decision

**Chosen:** `PollenSeries` (`pollen/series.py`) stores one station's counts for one pollen
type as a **sorted array of dates with a parallel prefix-sum array**:
- `prefix[i]` is the sum of the first *i* counts.
- A total over a date range is two binary searches (`bisect`) and one subtraction.
- Season start and end ("the day 5% / 95% of the year's pollen had been counted") is a binary
  search over the prefix sums themselves.
- The *k* worst days come from a **size-k min-heap**.
- The thermal-time curve in our model (`ThermalCurve`) also uses binary search over sorted
  degree-day bin edges.

**Alternative considered:** a plain dictionary from date to count. Range totals and season
start/end would scan every stored day, and worst days would sort the whole range.

**Why it affects correctness and performance:**
- **Performance:** the evaluation asks for many window totals. The climatology baseline alone
  sums a 7-day window in each of 18 training years for every day of 3 test years: about
  20,000 range queries. The recent-counts model feature adds one more window per day. On a
  36-year daily record (13,000 days), `benchmarks/range_queries.py` measures this workload at
  **about 0.008 s with prefix sums versus about 5.8 s with a dictionary scan (roughly
  800× slower; the exact ratio varies a little between runs)**.
- **Where the dictionary wins:** on small inputs, such as one season of about 250 days queried
  a handful of times, both are instant. Single-day lookups are O(1) for the dictionary versus
  O(log n), and adding a day in the middle is O(1) for the dictionary but means rebuilding the
  prefix array (O(n)). Our data is loaded once and then only queried, which is the case the
  chosen structure is built for.
- **Correctness:** sorted, de-duplicated dates make "not measured" exact. A missing day is
  absent from the arrays, so means and counts divide by the number of days actually measured
  instead of treating gaps as zero. Duplicates and negative counts are rejected when the
  series is built.

| Operation (n stored days, m days in range, B curve bins) | Chosen | Dictionary alternative |
|---|---|---|
| Build | O(n log n) sort + O(n) prefix | O(n) |
| Count on one day (`get`) | O(log n) | O(1) |
| Total / count / mean over a date range | O(log n) | O(n) |
| Day reaching X% of a range's total (season start/end) | O(log n) | O(m) scan |
| Top *k* days in a range | O(m log k) heap | O(m log m) sort |
| Thermal curve value for a degree-day total | O(log B) | O(B) scan |
| Insert a day in the middle | O(n) rebuild | O(1) |

## 4. Falsification line

If changing any measured count on or after day *d* changes any method's prediction for day *d*
(checked by `tests/test_model_evaluate.py::test_no_prediction_uses_counts_from_the_day_it_predicts_or_later`),
the system does not meet this spec, because its forecast scores would be using information a
real forecast could not have.
