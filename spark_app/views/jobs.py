import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Job explorer", "One job, minute by minute")
j, m, ep = ui.jobs(), ui.minutes(), ui.episodes()
j = j.sort_values(["spark_status", "start"])
lab = {x.app_id: f"{x.app_id} · {x.spark_status} · {x.start[:16]} · {x.trouble_windows} trouble windows"
       for x in j.itertuples()}
default = j[(j.spark_status == "FAILED") & (j.lead_min > 3)].app_id.head(1).tolist() or [j.app_id.iloc[0]]
app = st.selectbox("Job", list(lab), index=list(lab).index(default[0]), format_func=lab.get)
row = j[j.app_id == app].iloc[0]
mm = m[m.app_id == app].sort_values("minute")
ee = ep[ep.app_id == app]

c = st.columns(5)
c[0].metric("Result", row.spark_status)
c[1].metric("Runtime", f"{(pd.Timestamp(row.end) - pd.Timestamp(row.start)).total_seconds() / 60:.0f} min")
c[2].metric("Log lines", f"{int(mm.lines.sum()):,}")
c[3].metric("Problem lines", int(mm.problems.sum()))
c[4].metric("Warning time", "—" if pd.isna(row.lead_min) else f"{row.lead_min:.0f} min")

ui.card_open("Minute by minute", "Bars = problem lines · line = log volume · shaded = our alarms · red line = failure")
fig = go.Figure()
fig.add_scatter(x=mm.minute, y=mm.lines, name="Log lines", yaxis="y2", line=dict(color=ui.BLUE, width=1.5),
                fill="tozeroy", fillcolor=ui.hex_alpha(ui.BLUE, .12))
fig.add_bar(x=mm.minute, y=mm.problems, name="Problem lines", marker_color=ui.RED)
for e in ee.itertuples():
    fig.add_vrect(x0=e.start, x1=e.end, fillcolor=ui.SEV_COLOR[e.severity], opacity=.18, line_width=0)
if pd.notna(row.failure_time):
    fig.add_vline(x=pd.Timestamp(row.failure_time), line_color=ui.RED, line_dash="dash")
    fig.add_annotation(x=pd.Timestamp(row.failure_time), y=1, yref="paper", text="FAILED", showarrow=False,
                       font=dict(color=ui.RED))
fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, title="log lines"),
                  yaxis=dict(title="problem lines"))
st.plotly_chart(ui.fig_style(fig, 380), width="stretch")

left, right = st.columns([1, 1])
with left:
    ui.card_open("Alarms in this job")
    st.dataframe(ee[["episode_id", "start", "minutes", "severity", "problems", "detectors"]], hide_index=True,
                 width="stretch")
with right:
    ui.card_open("Workers and message types per minute")
    fig = go.Figure()
    fig.add_scatter(x=mm.minute, y=mm.containers, name="Active workers", line=dict(color=ui.GREEN))
    fig.add_scatter(x=mm.minute, y=mm.templates, name="Message types", line=dict(color=ui.ORANGE))
    st.plotly_chart(ui.fig_style(fig, 260), width="stretch")

left, right = st.columns([1, 1])
with left:
    ui.card_open("Response time", "Median task duration per minute (seconds)")
    fig = go.Figure(go.Scatter(x=mm.minute, y=mm.task_ms_p50 / 1000, mode="lines+markers", connectgaps=True,
                               line=dict(color=ui.CYAN), name="median task s"))
    st.plotly_chart(ui.fig_style(fig, 240, legend=False), width="stretch")
with right:
    ui.card_open("Memory, timeouts, restarts", "Lowest free memory (MB) · timeout and retry lines per minute")
    fig = go.Figure()
    fig.add_scatter(x=mm.minute, y=mm.mem_free_mb, name="Free memory MB", line=dict(color=ui.GREEN), connectgaps=True)
    fig.add_bar(x=mm.minute, y=mm.timeouts, name="Timeouts", marker_color=ui.ORANGE, yaxis="y2")
    fig.add_bar(x=mm.minute, y=mm.restarts, name="Retries/restarts", marker_color=ui.PURPLE, yaxis="y2")
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False))
    st.plotly_chart(ui.fig_style(fig, 240), width="stretch")
