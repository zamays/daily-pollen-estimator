# AI Log

Every session in which an LLM was used on this project. Tool: Claude Code (Claude Opus 5.5).

## 2026-12-06 — Session 1: setup, data check and check-in

- **Asked:** create a Python environment and a public GitHub repository for a daily pollen
  estimator using Deep Blue Data.
- **Kept:** virtual environment, folder layout, `.gitignore` that keeps downloaded data out of
  git, public repo `zamays/daily-pollen-estimator`.

- **Asked:** complete the project based on the original idea.
- **What the model found:** the Deep Blue dataset (Zhang & Steiner, PECM 2.0) is *simulated*
  pollen emissions for 1995–2014 and 2081–2100. It has no measured counts and no predictions
  for recent years, so my plan to check its predictions against the last 3 years was not
  possible with it.
- **Decision (mine):** pivot to researching pollen predictors and models, measuring how
  effective a public forecast is, and building my own model from the weather that drives
  pollen. The model searched for free measured data and found MeteoSwiss (measured counts) and
  the CAMS forecast via Open-Meteo (archive from 2023).
- **Kept:** MeteoSwiss loader, `PollenSeries` (sorted dates + prefix sums + top-k heap), first
  CLI, tests, draft SPEC.md, the check-in PDF. I asked it to stop after the check-in so I could
  review before continuing.
- **Rejected / changed:**
  - Dropped the Deep Blue data, the 1 TB Globus download and the xarray/netCDF dependencies.
  - Rejected US-only data: National Allergy Bureau counts are not freely downloadable.
  - The model's first SPEC draft said winter days were missing in every year. It checked the
    data, found this is only true before 2023 (automatic counters since then), and corrected
    the spec.

## 2026-12-06 — Session 2: completing the final deliverables

- **Asked:** use the Final Deliverables document to complete the project.
- **Kept:**
  - The CAMS forecast and weather client (`openmeteo.py`). It averages hourly CAMS values over
    6 UTC to 6 UTC so they match MeteoSwiss's daily mean.
  - Our model (`model.py`): a thermal-time curve (growing degree days) plus rain, wind,
    humidity and recent counts, fitted with least squares. Two baselines: persistence and
    climatology.
  - Scoring (`evaluate.py`): every method on the same days, MAE, log RMSE, bias, allergy-level
    accuracy and high-day recall/precision, using the official MeteoSwiss level thresholds.
  - Season timing (`season.py`), using binary search over the prefix sums.
  - A six-command CLI, a four-tab Streamlit app, a benchmark for the DS&A decision, and a
    55-test suite.
  - The falsification test: changing counts on or after day *d* must not change any prediction
    for day *d*.
- **Changed / rejected:**
  - Moved the package from `src/pollen` to a top-level `pollen/` folder. On this Mac, Python
    3.13 ignored the editable-install file (macOS had marked it hidden), so
    `python -m pollen` failed. With the new layout it runs from the repo folder with no install
    step, on any machine.
  - Added an automatic wait-and-retry after Open-Meteo returned "too many requests" while
    evaluating five stations in a row.
  - The model's first summary of the results was partly wrong. It said CAMS caught 22–63% of
    high days everywhere, but CAMS caught 0% for alder at 4 of 5 stations. It also said our
    weather-only model beat CAMS for grass "at most stations". The model recomputed every claim
    from all 15 station/pollen cases and the README now states only what the numbers show.
  - Checked that the tests catch real bugs by breaking the code 9 ways: a recent-counts window
    that includes day *d*, persistence reading day *d*, an exclusive range end, an off-by-one
    season day, a heap keeping the smallest days, the wrong side of a level threshold,
    calendar-day instead of 6–6 UTC averaging, methods scored on different days, and negative
    degree days. Every one made a test fail.
- **To verify myself before the video:** read SPEC.md next to the code, run the falsification
  test, and be able to explain the prefix-sum and heap code without notes.
