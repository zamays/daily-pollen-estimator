"""Streamlit app: How good are pollen forecasts?

Run with:  streamlit run streamlit_app.py

Four views:
  1. Measured counts   – daily counts for a year, the season total (prefix sums) and the
                         worst days (min-heap top-k).
  2. Season timing     – start, peak and end of every season (binary search on prefix sums).
  3. Forecast scorecard – the CAMS public forecast vs. baselines vs. our model.
  4. Next days         – our model's estimate from the live weather forecast.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from pollen import meteoswiss, pipeline
from pollen.evaluate import METHOD_LABELS
from pollen.season import all_seasons
from pollen.taxa import CAMS_VARIABLES, LEVEL_NAMES, Taxon

st.set_page_config(page_title="How good are pollen forecasts?", page_icon="🌼", layout="wide")


@st.cache_data(show_spinner="Loading stations…")
def stations() -> list[meteoswiss.Station]:
    return meteoswiss.load_stations()


@st.cache_data(show_spinner="Loading measured counts…")
def series_for(station: str, taxon_name: str):
    return pipeline.load_series(station, Taxon.from_name(taxon_name))


@st.cache_data(show_spinner="Downloading weather and forecasts, fitting models…")
def evaluation_for(station: str, taxon_name: str, train: tuple[int, int], test: tuple[int, int]):
    return pipeline.run_evaluation(
        station, Taxon.from_name(taxon_name),
        set(range(train[0], train[1] + 1)), set(range(test[0], test[1] + 1)),
    )


@st.cache_data(ttl=3600, show_spinner="Fetching the weather forecast…")
def next_days_for(station: str, days: int):
    return pipeline.forecast_next_days(station, days)


st.title("🌼 How good are pollen forecasts?")
st.caption(
    "Measured daily pollen counts from MeteoSwiss, compared with the CAMS public pollen forecast "
    "and a weather-driven model built in this project. Data: Source: MeteoSwiss; CAMS and ERA5 via Open-Meteo."
)

station_list = stations()
labels = {f"{s.name} ({s.code})": s.code for s in station_list}
with st.sidebar:
    st.header("Choose")
    station_label = st.selectbox("Station", list(labels), index=list(labels.values()).index("PBE"))
    station = labels[station_label]
    taxon_name = st.selectbox("Pollen type", [t.label for t in Taxon], index=1)
    taxon = Taxon.from_name(taxon_name)
    st.markdown("**Allergy levels (grains/m³, daily mean)**")
    lo, mod, high, vhigh = taxon.thresholds
    st.markdown(f"low {lo}–{mod - 1} · moderate {mod}–{high - 1} · high {high}–{vhigh - 1} · very high ≥ {vhigh}")

tab_counts, tab_season, tab_score, tab_next = st.tabs(
    ["📈 Measured counts", "🗓️ Season timing", "🎯 Forecast scorecard", "🔮 Next days"]
)

series = series_for(station, taxon_name)

with tab_counts:
    years = series.years()
    if not years:
        st.warning("No measurements for this station and pollen type.")
    else:
        year = st.select_slider("Year", options=years, value=years[-2] if len(years) > 1 else years[-1])
        k = st.slider("How many worst days", 1, 20, 5)
        start, end = date(year, 1, 1), date(year, 12, 31)
        c1, c2, c3 = st.columns(3)
        c1.metric("Measured days", f"{series.range_count(start, end):,}")
        c2.metric("Year total (grains/m³·days)", f"{series.range_total(start, end):,}")
        mean = series.range_mean(start, end)
        c3.metric("Mean per measured day", f"{mean:.1f}" if mean is not None else "–")
        days = series.between(start, end)
        df = pd.DataFrame({"day": [d.day for d in days], "grains/m³": [d.count for d in days]}).set_index("day")
        st.line_chart(df)
        top = series.top_days(k, start, end)
        st.subheader(f"Worst {k} days in {year}")
        st.dataframe(
            pd.DataFrame([{"rank": i, "day": d.day, "grains/m³": d.count, "level": LEVEL_NAMES[taxon.level(d.count)]}
                          for i, d in enumerate(top, 1)]),
            hide_index=True,
        )

with tab_season:
    seasons = all_seasons(series)
    if not seasons:
        st.warning("No pollen counted for this station and pollen type.")
    else:
        st.write("The season **starts** on the day 5% of the year's pollen had been counted and **ends** at 95%.")
        sdf = pd.DataFrame([{
            "year": s.year, "start": s.start, "peak day": s.peak_day, "end": s.end,
            "length (days)": s.length_days, "peak count": s.peak_count, "total": s.total,
            "measured days": s.measured_days,
        } for s in seasons])
        timing = pd.DataFrame({
            "start (day of year)": [s.start.timetuple().tm_yday for s in seasons],
            "peak (day of year)": [s.peak_day.timetuple().tm_yday for s in seasons],
            "end (day of year)": [s.end.timetuple().tm_yday for s in seasons],
        }, index=[s.year for s in seasons])
        st.line_chart(timing)
        st.dataframe(sdf, hide_index=True)
        st.caption("Counting switched from manual to automatic on 1 January 2023, so totals before and after may differ.")

with tab_score:
    if taxon not in CAMS_VARIABLES:
        st.info(f"The CAMS public forecast does not cover {taxon.label}; showing baselines and our model only. "
                "Pick alder, birch or grass to include CAMS.")
    c1, c2 = st.columns(2)
    train = c1.slider("Training years", 1995, 2022, (2005, 2022))
    test = c2.slider("Test years (CAMS archive starts 2023)", 2023, 2025, (2023, 2025))
    try:
        ev = evaluation_for(station, taxon_name, train, test)
    except (ValueError, RuntimeError) as err:
        st.error(str(err))
    else:
        st.write(f"Scored on **{len(ev.days)} days** where every method had a prediction and a count was measured.")
        rows = [{
            "method": METHOD_LABELS[s.method], "MAE (grains/m³)": round(s.mae, 1),
            "log RMSE (lower is better)": round(s.log_rmse, 2), "bias (grains/m³)": round(s.bias, 1),
            "level correct": f"{s.level_accuracy:.0%}",
            "high days caught": "n/a" if s.high_recall is None else f"{s.high_recall:.0%}",
            "high calls right": "n/a" if s.high_precision is None else f"{s.high_precision:.0%}",
        } for s in sorted(ev.scores, key=lambda s: s.log_rmse)]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        best = ev.best()
        st.success(f"Lowest log RMSE: **{METHOD_LABELS[best.method]}**.")
        show_year = st.select_slider("Show year", options=sorted(ev.test_years))
        frame = pd.DataFrame({"measured": ev.measured, **{METHOD_LABELS[k]: v for k, v in ev.predictions.items()}},
                             index=pd.to_datetime(ev.days))
        picked = st.multiselect("Lines", list(frame.columns), default=[c for c in frame.columns
                                if c in ("measured", METHOD_LABELS["cams"], METHOD_LABELS["model_recent"])])
        st.line_chart(frame.loc[frame.index.year == show_year, picked])
        st.caption("Our model uses observed weather for past days as a stand-in for the weather forecast, "
                   "so its scores are a best case for the weather inputs.")

with tab_next:
    days = st.slider("Days ahead", 1, 6, 3)
    try:
        rows = next_days_for(station, days)
    except (ValueError, RuntimeError) as err:
        st.error(str(err))
    else:
        df = pd.DataFrame(rows)
        if df.empty:
            st.warning("No weather forecast available.")
        else:
            df["estimate"] = df["estimate"].round(1)
            df["level"] = df["level"].map(lambda i: LEVEL_NAMES[i])
            st.dataframe(df.pivot(index="taxon", columns="day", values="level"))
            st.dataframe(df.pivot(index="taxon", columns="day", values="estimate"))
            st.caption("Our model with the live Open-Meteo weather forecast and MeteoSwiss's latest counts. "
                       "Outside the pollen season every estimate is near zero.")
