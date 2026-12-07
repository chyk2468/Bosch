import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Milestone 2 · Anomaly Detection", "Log Analysis Agent · unusual patterns & error spikes · early warnings with proof")
r, ep, f = ui.report(), ui.episodes(), ui.findings()
o, d = r["ours"], r["by_detector"]
alarms = int((ep.severity != "low").sum())
possible = r["failed_jobs"] - r["failed_with_no_problem_line_before_failure"]

c = st.columns(3)
c[0].markdown(ui.step(1, "Build the Log Analysis Agent", ui.BLUE, "🤖", f"{len(f)}", "AI reports, every claim cited",
                      ["what happened", "first warning sign", "likely cause", "next step", "fake proof → rejected"]),
              unsafe_allow_html=True)
c[1].markdown(ui.step(2, "Detect unusual patterns & error spikes", ui.ORANGE, "🚨", f"{alarms}", "alarms from 6 detectors",
                      ["threshold", "statistical", "ML · IsolationForest", f"{d['error_spike']} error-spike minutes",
                       "never sees the labels"]), unsafe_allow_html=True)
c[2].markdown(ui.step(3, "Early warning signals with evidence", ui.GREEN, "⏱️",
                      f"{o['failed_caught_before_failure']}/{r['failed_jobs']}", "failures warned before they happened",
                      [f"median {o['median_lead_min']:.0f} min early", f"{o['failed_caught_before_failure']} of {possible} possible",
                       f"{o['clean_jobs_with_alarm']}/{o['clean_succeeded_jobs']} false alarms", "metrics + logs + time window"]),
              unsafe_allow_html=True)

left, right = st.columns([1, 1])
with left:
    ui.card_open("Detectors", "Anomalous minutes found by each detector")
    fig = go.Figure(go.Bar(y=[ui.DET_LABEL[x] for x in d], x=list(d.values()), orientation="h",
                           marker_color=[ui.DET_COLOR[x] for x in d], text=list(d.values())))
    st.plotly_chart(ui.fig_style(fig, 300, legend=False), width="stretch")
with right:
    ui.card_open("First warning sign before a failure", "In the jobs we warned about")
    s = sorted(r["first_sign_counts"].items(), key=lambda x: x[1])
    fig = go.Figure(go.Bar(y=[ui.KIND_LABEL.get(k, k) for k, _ in s], x=[v for _, v in s], orientation="h",
                           marker_color=ui.PURPLE, text=[v for _, v in s]))
    st.plotly_chart(ui.fig_style(fig, 300, legend=False), width="stretch")

ui.card_open("Example: one alarm, explained by the agent", "Highest-confidence AI report")
best = max(f.values(), key=lambda x: float(x.get("confidence", 0))) if f else None
if best:
    a, b = st.columns([1, 1])
    with a:
        st.markdown(f"#### {best['headline']}")
        for key, name in [("what_happened", "What happened"), ("early_signal", "First warning sign"),
                          ("likely_cause", "Likely cause"), ("recommended_action", "Next step")]:
            st.markdown(f"**{name}:** {best.get(key, '')}")
    with b:
        ev = ui.evidence()
        for e in ev[ev.evidence_id.isin(best["evidence_ids"])].sort_values("evidence_id").itertuples():
            st.markdown(f'<div class="lp-ev"><b>{e.evidence_id}</b>\n{e.text}</div>', unsafe_allow_html=True)

st.write("")
p = st.columns(3)
p[0].page_link("views/anomalies.py", label="See every alarm with proof →", icon=":material/warning:")
p[1].page_link("views/early_warning.py", label="Warning time per failed job →", icon=":material/notifications_active:")
p[2].page_link("views/jobs.py", label="Watch one job minute by minute →", icon=":material/timeline:")
