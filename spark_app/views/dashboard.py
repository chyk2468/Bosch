import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Dashboard", "Spark cluster health at a glance")
m, ep, j, r, w = ui.minutes(), ui.episodes(), ui.jobs(), ui.report(), ui.windows()
m["day"] = pd.to_datetime(m["minute"]).dt.floor("D")
daily = m.groupby("day").agg(lines=("lines", "sum"), problems=("problems", "sum"), warn=("warn", "sum"),
                             error=("error", "sum"), anomalies=("n_detectors", lambda s: (s > 0).sum())).reset_index()
daily = daily[daily.day >= "2017-01-01"]
ours = r["ours"]

# ---- KPI row ----
c = st.columns(4)
ui.kpi(c[0], f"{m.lines.sum() / 1e6:.1f}M", "Log lines", ui.BLUE, f"{r['jobs']} Spark jobs · {len(m):,} minutes", daily.lines, icon="📄")
ui.kpi(c[1], f"{int(m.problems.sum()):,}", "Real problem lines", ui.RED,
       f"{int(m.warn.sum() + m.error.sum()):,} WARN+ERROR, harmless removed", daily.problems, icon="🔥")
ui.kpi(c[2], f"{len(ep[ep.severity != 'low'])}", "Anomaly alarms", ui.ORANGE,
       f"{len(ep)} episodes · {(ep.severity == 'high').sum()} high", daily.anomalies, icon="🚨")
ui.kpi(c[3], f"{ours['failed_caught_before_failure']}/{r['failed_jobs']}", "Failures warned early", ui.GREEN,
       f"median {ours['median_lead_min']:.0f} min before failure",
       j[j.spark_status == "FAILED"].sort_values("start").lead_min.fillna(0).clip(lower=0), icon="⏱️")

st.write("")
b = st.columns(5)
tot_lines = m.lines.sum()
b[0].metric("Error rate", f"{m.problems.sum() / tot_lines:.3%}", help="Real problem lines / all lines")
b[1].metric("Median task time", f"{m.task_ms_p50.median() / 1000:.1f} s", help="Response time: 'Finished task … in N ms'")
b[2].metric("Timeouts", f"{int(m.timeouts.sum()):,}", help="timed out / timeout / connection quiet")
b[3].metric("Retries & restarts", f"{int(m.restarts.sum()):,}", help="resubmit / retrying / restart lines")
b[4].metric("Jobs restarted", f"{m[m.attempt > 1].app_id.nunique()}", help="Jobs that needed a 2nd attempt")
left, right = st.columns([2.1, 1])
with left:
    ui.card_open("Log activity overview", "Problem lines vs. anomaly alarms per day (2017)")
    fig = go.Figure()
    fig.add_scatter(x=daily.day, y=daily.problems, name="Problem lines", mode="lines+markers",
                    line=dict(color=ui.PURPLE, width=2.5, shape="spline"), fill="tozeroy", fillcolor=ui.hex_alpha(ui.PURPLE, .25))
    fig.add_scatter(x=daily.day, y=daily.anomalies, name="Anomalous minutes", mode="lines+markers", yaxis="y2",
                    line=dict(color=ui.GREEN, width=2.5, shape="spline"), fill="tozeroy", fillcolor=ui.hex_alpha(ui.GREEN, .15))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False))
    st.plotly_chart(ui.fig_style(fig, 340), width="stretch")
with right:
    ui.card_open("Kinds of trouble", "5-minute windows with each problem kind")
    k = w[w.label == 1].assign(kinds=w.kinds.str.split(",")).explode("kinds").kinds.value_counts()
    k = k.reindex(list(ui.KIND_LABEL)).fillna(0)
    labels = [ui.KIND_LABEL[x] for x in k.index]
    fig = go.Figure(go.Scatterpolar(r=list(k.values) + [k.values[0]], theta=labels + [labels[0]], fill="toself",
                                    line=dict(color=ui.PURPLE), fillcolor=ui.hex_alpha(ui.PURPLE, .45)))
    fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(gridcolor=ui.LINE, showticklabels=False),
                                 angularaxis=dict(gridcolor=ui.LINE)))
    st.plotly_chart(ui.fig_style(fig, 340, legend=False), width="stretch")

c1, c2, c3 = st.columns([1, 1, 1])
with c1:
    ui.card_open("Job outcomes", "Spark's own final verdict")
    s = j.spark_status.value_counts()
    fig = go.Figure(go.Pie(labels=s.index, values=s.values, hole=.65,
                           marker=dict(colors=[{"SUCCEEDED": ui.GREEN, "FAILED": ui.RED}.get(x, ui.MUTED) for x in s.index])))
    fig.update_traces(textinfo="value")
    st.plotly_chart(ui.fig_style(fig, 260), width="stretch")
with c2:
    ui.card_open("Detectors", "Anomalous minutes found by each detector")
    d = r["by_detector"]
    fig = go.Figure(go.Bar(y=[ui.DET_LABEL[x] for x in d], x=list(d.values()), orientation="h",
                           marker_color=[ui.DET_COLOR[x] for x in d], text=list(d.values())))
    st.plotly_chart(ui.fig_style(fig, 260, legend=False), width="stretch")
with c3:
    ui.card_open("Ours vs. simple rule", "Simple rule = alarm whenever an ERROR line appears")
    b = r["baseline_any_error_line"]
    fig = go.Figure()
    fig.add_bar(name="LogPulse", x=["Failures warned early", "Healthy jobs with false alarm"],
                y=[ours["failed_caught_before_failure"], ours["clean_jobs_with_alarm"]], marker_color=ui.BLUE)
    fig.add_bar(name="ERROR-line rule", x=["Failures warned early", "Healthy jobs with false alarm"],
                y=[None, b["clean_jobs_with_alarm"]], marker_color=ui.MUTED)
    st.plotly_chart(ui.fig_style(fig, 260), width="stretch")
    st.caption(f"Healthy jobs: {ours['clean_succeeded_jobs']}. The ERROR-line rule alarms on all of them, because "
               "normal Spark shutdown writes ERROR lines.")

ui.card_open("Latest high-severity alarms", "Click 'Anomalies' in the menu for proof and the AI report")
f = ui.findings()
top = ep[ep.severity == "high"].sort_values("start", ascending=False).head(8).copy()
top = top.merge(j[["app_id", "spark_status"]], on="app_id", how="left")
top["AI report"] = top.episode_id.map(lambda x: f[x]["headline"] if x in f else "—")
st.dataframe(top[["episode_id", "app_id", "start", "minutes", "problems", "detectors", "spark_status", "AI report"]]
             .rename(columns={"spark_status": "job result"}), hide_index=True, width="stretch")
