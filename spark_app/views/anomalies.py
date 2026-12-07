import pandas as pd
import plotly.express as px
import streamlit as st

import ui

ui.setup("Anomalies", "Log Analysis Agent")
ep, ev, j, f = ui.episodes(), ui.evidence(), ui.jobs(), ui.findings()
ep = ep.merge(j[["app_id", "spark_status"]], on="app_id", how="left")

c1, c2, c3 = st.columns([1.2, 1.6, 1])
sev = c1.multiselect("Severity", ["high", "medium", "low"], default=["high", "medium"])
dets = c2.multiselect("Detector", list(ui.DET_LABEL), format_func=ui.DET_LABEL.get)
only_ai = c3.toggle("Only with AI report", value=False)
d = ep[ep.severity.isin(sev)]
if dets:
    d = d[d.detectors.apply(lambda x: any(k in x for k in dets))]
if only_ai:
    d = d[d.episode_id.isin(f)]

k = st.columns(4)
k[0].metric("Alarms shown", len(d))
k[1].metric("High severity", int((d.severity == "high").sum()))
k[2].metric("Jobs affected", d.app_id.nunique())
k[3].metric("AI reports", int(d.episode_id.isin(f).sum()))

ui.card_open("When alarms fired", "Each dot is one anomaly episode; size = problem lines")
fig = px.scatter(d, x="start", y="app_id", color="severity", size=d.problems.clip(lower=1) ** .5,
                 color_discrete_map=ui.SEV_COLOR, hover_data=["episode_id", "minutes", "problems", "detectors"])
fig.update_yaxes(showticklabels=False, title="job")
st.plotly_chart(ui.fig_style(fig, 300), width="stretch")

if d.empty:
    st.info("No alarms match these filters.")
    st.stop()

d = d.assign(has_ai=d.episode_id.isin(f)).sort_values(["has_ai", "max_detectors", "problems"], ascending=False)
labels = {x.episode_id: f"{'🤖 ' if x.has_ai else ''}{x.episode_id} · job {x.app_id} · {pd.Timestamp(x.start):%d %b %H:%M} · "
                        f"{x.severity} · {x.problems} problem lines · {x.spark_status or 'UNKNOWN'}"
          for x in d.head(400).itertuples()}
eid = st.selectbox("Pick an alarm", list(labels), format_func=labels.get)
a = ep[ep.episode_id == eid].iloc[0]

m = st.columns(5)
m[0].metric("Severity", a.severity.upper())
m[1].metric("Lasted", f"{a.minutes} min")
m[2].metric("Problem lines", int(a.problems))
m[3].metric("New error types", int(a.new_templates))
m[4].metric("Job result", a.spark_status or "UNKNOWN")
st.markdown("Detectors: " + " ".join(ui.pill(x.replace("_", " "), ui.PURPLE) for x in a.detectors), unsafe_allow_html=True)

left, right = st.columns([1, 1])
with left:
    ui.card_open("🤖 AI report", "Log Analysis Agent: every claim must cite the proof on the right")
    r = f.get(eid)
    if r:
        st.caption(f"{r['model']} · confidence {float(r.get('confidence', 0)):.0%}")
        st.markdown(f"#### {r['headline']}")
        for key, name in [("what_happened", "What happened"), ("early_signal", "First warning sign"),
                          ("likely_cause", "Likely cause"), ("impact", "Impact"),
                          ("recommended_action", "Recommended action")]:
            if r.get(key):
                st.markdown(f"**{name}:** {r[key]}")
        st.markdown("Cites: " + " ".join(ui.pill(x, ui.BLUE) for x in r.get("evidence_ids", [])), unsafe_allow_html=True)
    else:
        st.info("No AI report for this alarm yet. Run:\n\n"
                f"`uv run python -m logpulse.spark.agent --id {eid}`")
with right:
    ui.card_open("🔎 Proof", "Metrics and the log lines behind this alarm")
    color = {"metrics": ui.BLUE, "harmless": ui.MUTED, "other": ui.MUTED}
    for e in ev[ev.episode_id == eid].sort_values("evidence_id").itertuples():
        c = color.get(e.kind, ui.RED)
        st.markdown(f'<div class="lp-ev" style="border-left-color:{c}"><b>{e.evidence_id}</b> · '
                    f'{ui.KIND_LABEL.get(e.kind, e.kind)}\n{e.text}</div>', unsafe_allow_html=True)
