"""Problems: timeline of anomaly episodes per service; pick one to see its proof and the AI report."""
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import yaml

st.set_page_config(page_title="Problems · LogPulse", layout="wide")
duckdb.sql("SET TimeZone = 'UTC'")
ROOT = Path(__file__).resolve().parents[2]
G, FX = ROOT / "data/gold", ROOT / "tests/fixtures"
AN = G / "anomalies.parquet" if (G / "anomalies.parquet").exists() else FX / "anomalies.parquet"
EV = G / "evidence.parquet" if (G / "evidence.parquet").exists() else FX / "evidence.parquet"
FD = G / "findings.jsonl"
incidents = yaml.safe_load((ROOT / "configs/incidents.yaml").read_text()).get("incidents") or []

st.title("Problems")
if AN.parent == FX:
    st.warning("Showing practice data. Run `.\\run.ps1 detect` for the real problems.")

an = duckdb.sql(f"SELECT * FROM '{AN.as_posix()}'").df()
ev = duckdb.sql(f"SELECT * FROM '{EV.as_posix()}'").df()
findings = {}
if FD.exists():
    for line in FD.read_text(encoding="utf-8").splitlines():
        if line.strip():
            f = json.loads(line)
            for aid in f["anomaly_ids"]:
                findings[aid] = f

c1, c2, c3 = st.columns([2, 1, 1])
sev = c1.multiselect("How serious", ["high", "medium", "low"], default=["high", "medium"])
focus = c2.selectbox("Zoom to", ["Whole dataset"] + [i["id"] for i in incidents])
only_ai = c3.checkbox("Only problems with an AI report", value=False)
show_quiet = c3.checkbox("Also show alarms the ML model judged harmless", value=False)
d = an[an.severity.isin(sev) & an.status.isin(["active"] + (["suppressed_model"] if show_quiet else []))]
if focus != "Whole dataset":
    inc = next(i for i in incidents if i["id"] == focus)
    t0, t1 = pd.Timestamp(inc["start"]) - pd.Timedelta(hours=36), pd.Timestamp(inc["end"]) + pd.Timedelta(hours=6)
    d = d[(d.end >= t0) & (d.start <= t1)]
if only_ai:
    d = d[d.anomaly_id.isin(findings)]

k1, k2, k3, k4 = st.columns(4)
k1.metric("Problems shown", len(d))
k2.metric("High", int((d.severity == "high").sum()))
k3.metric("Parts affected", d.service.nunique())
k4.metric("AI reports", int(d.anomaly_id.isin(findings).sum()))
if "p_real" in an:
    st.caption(f"🤖 ML model (trouble judge): confirmed {int(((an.status == 'active') & (an.persistence_windows == 1) & an.p_real.notna() & ~an.detectors.apply(lambda x: 'new_template' in list(x))).sum())} "
               f"short bursts the old rule would have dropped, and kept {int((an.status == 'suppressed_model').sum())} "
               "spotter alarms quiet as probably harmless.")

if d.empty:
    st.info("No problems match these filters.")
    st.stop()

plot = d.assign(end=d.end.where(d.end > d.start, d.start + pd.Timedelta(minutes=5)),
                kind=d.signal_type.str.replace("_", " "),
                shown=np.where(d.status == "suppressed_model", "judged harmless", d.severity))
fig = px.timeline(plot, x_start="start", x_end="end", y="service", color="shown",
                  color_discrete_map={"high": "#d62728", "medium": "#ff7f0e", "low": "#9ecae1",
                                      "judged harmless": "#7f7f7f"},
                  hover_data=["kind", "score", "anomaly_id"] + (["p_real"] if "p_real" in plot else []),
                  title="When each part had a problem")
for inc in incidents:
    if focus != "Whole dataset" and inc["id"] != focus:
        continue
    fig.add_vrect(x0=inc["start"], x1=inc["end"], fillcolor="red", opacity=0.08, line_width=0,
                  annotation_text=inc["id"])
fig.update_yaxes(categoryorder="category ascending")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Pick a problem")
d = d.assign(has_ai=d.anomaly_id.isin(findings)).sort_values(["has_ai", "score"], ascending=False)
labels = {r.anomaly_id: f"{'🤖 ' if r.has_ai else ''}{'🔇 ' if r.status == 'suppressed_model' else ''}"
                        f"{r.start:%d %b %H:%M} · {r.service} · "
                        f"{r.signal_type.replace('_', ' ')} · {r.severity} ({r.score:.3f})"
          for r in d.head(300).itertuples()}
aid = st.selectbox("Problem", list(labels), format_func=labels.get)
a = an[an.anomaly_id == aid].iloc[0]

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Part", a.service)
m2.metric("Kind", a.signal_type.replace("_", " "))
m3.metric("Seen", f"{a.metric}: {a.observed:.3g}", f"normal {a.expected:.3g}", delta_color="off")
m4.metric("Lasted", f"{int(a.persistence_windows) * 5} min")
pr = a.get("p_real") if "p_real" in a else None
m5.metric("ML model", "—" if pr is None or pd.isna(pr) else f"{pr:.0%} real",
          help="Chance this is real trouble, from the LightGBM trouble judge. The alarm needs 50%.")

f = findings.get(aid)
st.markdown("### 🤖 Report")
if f:
    tag = "fill-in-the-blank (no AI key yet)" if f["model"] == "template-fallback" else f"AI: {f['model']}"
    st.caption(f"{tag} · confidence {f['confidence']:.0%}")
    st.markdown(f"**{f['headline']}**")
    st.markdown(f"- **What happened:** {f['what_happened']}\n- **First sign:** {f['early_signal']}\n"
                f"- **Likely cause:** {f['likely_cause']}")
    for q in f.get("open_questions") or []:
        st.caption("Open question: " + q)
else:
    st.caption("No report for this one yet. Run `.\\run.ps1 agent` (top 10) "
               "or `uv run python -m logpulse.agents.log_analyst --id " + aid + "`.")

st.markdown("### 🔎 Proof")
e = ev[ev.anomaly_id == aid]
if e.empty:
    st.caption("No proof items stored for this problem.")
for r in e.itertuples():
    with st.expander(f"{r.evidence_id} · {r.kind.replace('_', ' ')}", expanded=r.kind != "log_snippet"):
        st.text(r.text)
