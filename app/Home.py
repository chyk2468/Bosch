"""LogPulse home: dataset map + headline numbers. Falls back to tests/fixtures until real data lands.
  uv run streamlit run app/Home.py
"""
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="LogPulse", layout="wide")
duckdb.sql("SET TimeZone = 'UTC'")
ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data/silver/events"
EVENTS = (f"read_parquet('{(REAL / '*/*/*.parquet').as_posix()}', hive_partitioning=true)"
          if any(REAL.glob("*/*/*.parquet")) else f"'{(ROOT / 'tests/fixtures/events.parquet').as_posix()}'")

st.title("LogPulse · Predictive Incident Intelligence")
if "fixtures" in EVENTS:
    st.warning("Showing fixture data. Run `.\\run.ps1 parse` to load the real BGL logs.")


@st.cache_data
def q(sql: str):
    return duckdb.sql(sql).df()


head = q(f"""SELECT count(*) AS lines, count(DISTINCT service) AS services,
                    count(DISTINCT template_id) AS templates, min(ts) AS first, max(ts) AS last,
                    count(*) FILTER (is_error) AS errors FROM {EVENTS}""").iloc[0]
c = st.columns(5)
c[0].metric("Log lines", f"{head.lines / 1e6:.2f} M", help=f"{head.lines:,}")
c[1].metric("Parts", int(head.services))
c[2].metric("Message types", f"{head.templates:,}")
c[3].metric("Error lines", f"{head.errors / 1e6:.2f} M", help=f"{head.errors:,}")
c[4].metric("Days", f"{(head['last'] - head['first']).days}")
import pandas as pd

_utc = lambda t: pd.Timestamp(t).tz_convert("UTC") if pd.Timestamp(t).tzinfo else pd.Timestamp(t)
st.caption(f"{_utc(head['first']):%d %b %Y %H:%M} → {_utc(head['last']):%d %b %Y %H:%M} UTC · "
           "a supercomputer's diary (BGL, Loghub)")

left, right = st.columns(2)
by_svc = q(f"SELECT service, level, count(*) AS n FROM {EVENTS} GROUP BY ALL ORDER BY n DESC")
left.plotly_chart(px.bar(by_svc, x="service", y="n", color="level", log_y=True,
                         title="Lines per service and level"), use_container_width=True)
daily = q(f"SELECT date_trunc('day', ts) AS day, service, count(*) AS n FROM {EVENTS} GROUP BY ALL ORDER BY day")
right.plotly_chart(px.line(daily, x="day", y="n", color="service", log_y=True,
                           title="Daily volume per service"), use_container_width=True)
