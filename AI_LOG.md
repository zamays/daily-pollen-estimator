# AI Log

Every session in which an LLM was used on this project.

## 2026-12-06 — Claude Code (Claude Opus 5.5)

**Session 1: project setup.**
- **Asked:** create a Python environment and a public GitHub repository for a daily pollen
  estimator using Deep Blue Data.
- **Kept:** virtual environment, folder layout, `.gitignore` that keeps large data out of git,
  public repo `zamays/daily-pollen-estimator`.

**Session 1 (continued): check whether the data supports the idea, then build the check-in.**
- **Asked:** complete the project based on the original idea.
- **What the model found:** the Deep Blue dataset (Zhang & Steiner, PECM 2.0) is *simulated*
  pollen emissions for 1995–2014 and 2081–2100. It has no measured counts and no predictions
  for recent years, so my original plan (check its predictions against the last 3 years) was
  not possible with it.
- **Decision (mine):** pivot to evaluating public pollen forecasts against measured counts and
  building my own weather-driven model. The model then searched for free measured data and
  found MeteoSwiss (measured, free) and the CAMS forecast via Open-Meteo (free, 2022 onward).
- **Kept:** MeteoSwiss loader, `PollenSeries` class (sorted dates + prefix sums + top-k
  heap), CLI with `stations`, `load` and `top` commands, tests, draft SPEC.md.
- **Rejected / changed:**
  - Dropped the Deep Blue data, the 1 TB Globus download, and the xarray/netCDF dependencies.
  - Rejected US-only data: National Allergy Bureau counts are not freely downloadable.
  - Checked that the tests catch bugs by temporarily breaking `range_total` (wrong binary
    search on the end date) and `top_days` (heap kept the smallest days). Both changes made
    tests fail, so the tests were kept as written.
- **Still to verify myself:** the claims in SPEC.md section 3 and the data assumptions, before
  the final submission.
