import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Early warning", "Did we warn before the job failed?")
j, r = ui.jobs(), ui.report()
o = r["ours"]
fail = j[j.spark_status == "FAILED"].copy()
fail["result"] = fail.lead_min.apply(lambda x: "warned early" if pd.notna(x) and x >= 0
                                     else ("alarm only after failure" if pd.notna(x) else "no alarm"))

c = st.columns(4)
ui.kpi(c[0], f"{o['failed_caught_before_failure']} / {r['failed_jobs']}", "Failures warned early", ui.GREEN,
       f"{o['recall']:.0%} of failed jobs", icon="✅")
ui.kpi(c[1], f"{o['median_lead_min']:.0f} min", "Median warning time", ui.BLUE, f"average {o['mean_lead_min']:.0f} min", icon="⏱️")
ui.kpi(c[2], f"{o['clean_jobs_with_alarm']} / {o['clean_succeeded_jobs']}", "Healthy jobs with false alarm", ui.ORANGE,
       f"ERROR-line rule: {r['baseline_any_error_line']['clean_jobs_with_alarm']} / {o['clean_succeeded_jobs']}", icon="🔕")
silent = r["failed_with_no_problem_line_before_failure"]
ui.kpi(c[3], f"{silent}", "Failed with no warning lines", ui.RED, "no WARN/ERROR before the crash: nothing to see", icon="🤐")

st.write("")
left, right = st.columns([2, 1])
with left:
    ui.card_open("Warning time per failed job", "Minutes between our first alarm and the failure (higher = earlier)")
    f = fail.sort_values("lead_min", ascending=False)
    colors = [ui.GREEN if x == "warned early" else (ui.ORANGE if x == "alarm only after failure" else ui.RED)
              for x in f.result]
    fig = go.Figure(go.Bar(x=f.app_id, y=f.lead_min.fillna(0).clip(lower=0, upper=120), marker_color=colors,
                           customdata=f[["result", "first_sign"]].fillna("-"),
                           hovertemplate="job %{x}<br>%{y:.0f} min early<br>%{customdata[0]}<br>first sign: %{customdata[1]}"))
    fig.update_xaxes(showticklabels=False, title="failed jobs")
    fig.update_yaxes(title="minutes of warning (capped at 120)")
    st.plotly_chart(ui.fig_style(fig, 330, legend=False), width="stretch")
with right:
    ui.card_open("First warning sign", "What we saw first, in jobs we warned about")
    s = pd.Series(r["first_sign_counts"]).sort_values()
    fig = go.Figure(go.Bar(y=[ui.KIND_LABEL.get(x, x) for x in s.index], x=s.values, orientation="h",
                           marker_color=ui.PURPLE, text=s.values))
    st.plotly_chart(ui.fig_style(fig, 330, legend=False), width="stretch")

ui.card_open("All failed jobs", "Spark's own verdict = FAILED")
st.dataframe(fail[["app_id", "start", "failure_time", "first_alarm", "lead_min", "first_sign", "alarms", "result"]]
             .sort_values("start").rename(columns={"lead_min": "warning (min)"}),
             hide_index=True, width="stretch")
st.caption("How it works: six detectors (error spike, volume jump, new error type, slow tasks, low memory, IsolationForest) watch every minute "
           "of every job. They never see the labels. An alarm = medium or high severity. We then check, for each job Spark "
           "marked FAILED, whether our first alarm came before the failure line.")
