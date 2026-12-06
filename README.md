# Daily Pollen Estimator

SI 507 final project. A daily pollen estimator that compares historical **predicted** pollen
counts against **observed** values, using a free dataset from the University of Michigan's
[Deep Blue Data](https://deepblue.lib.umich.edu/data) repository.

## Motivation

I'm affected by pollen and interested in prediction and in making useful information
available to the public. The original dataset includes predicted pollen counts; we now have
three additional years of actual observations that weren't available when it was published,
so this project evaluates how well those predictions held up.

## Data

- **Source:** Deep Blue Data (historical and predicted pollen counts)
- **Size:** ~1 TB in full, transferred with [Globus](https://www.globus.org/)
- **Scope:** a smaller time window and/or sampled subset to keep the working dataset manageable

Raw and processed data are **not** committed to this repository (see `.gitignore`).
Download data into `data/raw/`; derived files go in `data/processed/`. Small samples suitable
for sharing can go in `data/sample/`.

## Project layout

```
src/pollen/      Python package (data loading, sampling, evaluation)
notebooks/       Exploratory analysis
tests/           pytest tests
data/raw/        Downloaded data (git-ignored)
data/processed/  Derived data (git-ignored)
data/sample/     Small committed samples
```

## Setup

Requires Python 3.13.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
pytest
```
