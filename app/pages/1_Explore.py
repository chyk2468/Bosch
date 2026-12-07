"""Explore: error_rate / volume per service with incident bands, hour-of-day profile, top templates."""
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st
import yaml

st.set_page_config(page_title="Explore · LogPulse", layout="wide")
ROOT = Path(__file__).resolve().parents[2]
gold = ROOT / "data/gold/window_metrics.parquet"
WM = gold if gold.exists() else ROOT / "tests/fixtures/window_metrics.parquet"
incidents = yaml.safe_load((ROOT / "configs/incidents.yaml").read_text()).get("incidents") or []

st.title("Explore")
if WM != gold:
    st.warning("Showing fixture window metrics. Run `.\\run.ps1 metrics` after the parse.")

wm = duckdb.sql(f"SELECT * FROM '{WM.as_posix()}'").df()
services = sorted(wm.service.unique())
pick = st.multiselect("Services", services, default=services[:4])
metric = st.radio("Metric", ["error_rate", "log_count", "error_count", "unique_templates"], horizontal=True)
d = wm[wm.service.isin(pick)]

fig = px.line(d, x="window_start", y=metric, color="service", title=f"{metric} per 5-minute window")
for inc in incidents:
    fig.add_vrect(x0=inc["start"], x1=inc["end"], fillcolor="red", opacity=0.15, line_width=0,
                  annotation_text=inc["id"])
st.plotly_chart(fig, use_container_width=True)

d = d.assign(hour=d.window_start.dt.hour)
prof = d.groupby(["service", "hour"], as_index=False)[metric].median()
st.plotly_chart(px.line(prof, x="hour", y=metric, color="service",
                        title=f"Hour-of-day median {metric} (is the daily pattern real?)"),
                use_container_width=True)
