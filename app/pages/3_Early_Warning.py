"""Early warning: for one chosen failure, when did each kind of warning sign first appear, and how
many minutes before the failure started? Reads detector scores already computed by detect.run."""
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml
from plotly.subplots import make_subplots

st.set_page_config(page_title="Early warning · LogPulse", layout="wide")
duckdb.sql("SET TimeZone = 'UTC'")
ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "data/gold"
need = [G / f for f in ("window_metrics.parquet", "window_scores.parquet", "silence.parquet")]
st.title("Early warning")
if not all(p.exists() for p in need):
    st.warning("Run `.\\run.ps1 metrics` and `.\\run.ps1 detect` first.")
    st.stop()

cfg = yaml.safe_load((ROOT / "configs/incidents.yaml").read_text())
incidents = cfg["incidents"]
c1, c2 = st.columns([1, 1])
inc = next(i for i in incidents if i["id"] == c1.selectbox("Failure", [i["id"] for i in incidents]))
hours = c2.slider("Look back (hours before the failure)", 6, 48, 36, step=6)
t_fail, t_end = pd.Timestamp(inc["start"]), pd.Timestamp(inc["end"])
t0 = t_fail - pd.Timedelta(hours=hours)
svcs = inc["services"]
st.caption(f"{inc['id']}: {t_fail:%d %b %Y %H:%M} → {t_end:%H:%M} UTC · parts: {', '.join(svcs)} · "
           f"failure type in the answer key: {inc.get('alert_type', '?')}")


def q(path, extra=""):
    return duckdb.sql(f"SELECT * FROM '{path.as_posix()}' WHERE window_start BETWEEN '{t0}' AND '{t_end}' {extra}").df()


svc_list = ", ".join(f"'{s}'" for s in svcs)
wm = q(need[0], f"AND window_size = '5m' AND service IN ({svc_list})")
sc = q(need[1], f"AND service IN ({svc_list})")
# simple rule = error_count above its 99th percentile in the normal week (same as detect.run.static_p99)
p99 = duckdb.sql(f"""SELECT service, quantile_cont(error_count, 0.99) AS p99 FROM '{need[0].as_posix()}'
                     WHERE window_size = '5m' AND window_start < '{cfg["baseline"]["train_end"]}'
                     GROUP BY 1""").df()
wm = wm.merge(p99, on="service", how="left")
sc = sc.drop(columns="static").merge(
    wm.assign(static=wm.error_count > wm.p99)[["window_start", "service", "static"]],
    on=["window_start", "service"], how="left").fillna({"static": False})
si = q(need[2])
THRESH = float(yaml.safe_load((ROOT / "configs/detection.yaml").read_text()).get("judge", {}).get("threshold", 0.5))
AN = G / "anomalies.parquet"
alarms = duckdb.sql(f"""SELECT service, start FROM '{AN.as_posix()}' WHERE status = 'active'
                        AND severity IN ('high', 'medium') AND service IN ({svc_list})
                        AND start BETWEEN '{t0}' AND '{t_end}' ORDER BY start""").df() if AN.exists() else pd.DataFrame()

# ---- first sign of each kind (score threshold = the same 0.98 the alarm uses; silence is weaker, 0.9)
KINDS = [("s_new_template", 0.5, "🆕 New message type appeared"),
         ("s_volume_z", 0.98, "📈 Unusual number of messages"),
         ("s_seasonal_z", 0.98, "⚠️ Error rate far from normal"),
         ("s_poisson_tail", 0.98, "💥 Burst of rare errors"),
         ("s_cusum", 0.98, "🐢 Slow, steady creep in errors"),
         ("p_real", THRESH, "🤖 ML model: real trouble"),
         ("static", 0.5, "📏 Simple rule alarm (for comparison)")]
rows = []
for col, thr, label in KINDS:
    if col not in sc:
        continue
    hit = sc[sc[col].astype(float) >= thr].sort_values("window_start")
    rows.append((label, hit.window_start.iloc[0] if len(hit) else None, hit.service.iloc[0] if len(hit) else "—"))
quiet = si[si.s_silence >= 0.9].sort_values("window_start")
rows.insert(0, ("🤫 System went unusually quiet (weak sign)", quiet.window_start.iloc[0] if len(quiet) else None, "SYSTEM"))
# our alarm = the first active episode (spotters flagged it AND the ML model judged it real trouble)
rows.insert(len(rows) - 1, ("🚨 OUR ALARM (spotters + ML model)", alarms.start.iloc[0] if len(alarms) else None,
                            alarms.service.iloc[0] if len(alarms) else "—"))


def lead(t):
    if t is None:
        return "not seen"
    m = (t_fail - t).total_seconds() / 60
    if m >= 120:
        return f"{m / 60:.0f} h before"
    return f"{m:.0f} min before" if m > 0 else ("at the start" if m > -5 else f"{-m:.0f} min after start")


tbl = pd.DataFrame([{"Warning sign": l, "Part": s, "First seen (UTC)": (f"{t:%d %b %H:%M}" if t is not None else "—"),
                     "Compared with failure start": lead(t)} for l, t, s in rows])
seen = [r for r in rows if r[1] is not None and not any(w in r[0] for w in ("ALARM", "Simple", "ML model"))]
first = min(seen, key=lambda r: r[1]) if seen else None
ours = next(r for r in rows if "OUR ALARM" in r[0])

k1, k2, k3 = st.columns(3)
k1.metric("Earliest sign", lead(first[1]) if first else "none", first[0].split(" ", 1)[1] if first else "",
          delta_color="off")
k2.metric("Our alarm", lead(ours[1]))
k3.metric("Signs seen", f"{len(seen)} of {sum(not any(w in r[0] for w in ('ALARM', 'Simple', 'ML model')) for r in rows)}")

# ---- chart: errors, messages, system quiet, with the first-sign markers
fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04,
                    subplot_titles=("Error rate (share of messages that are errors)", "Messages every 5 minutes",
                                    "Whole system: messages in the last 6 hours"))
for s in svcs:
    d = wm[wm.service == s]
    fig.add_trace(go.Scatter(x=d.window_start, y=d.error_rate, name=f"{s} error rate", mode="lines"), 1, 1)
    fig.add_trace(go.Scatter(x=d.window_start, y=d.log_count, name=f"{s} messages", mode="lines"), 2, 1)
fig.add_trace(go.Scatter(x=si.window_start, y=si.vol6h, name="system, last 6 h", mode="lines",
                         line=dict(color="gray")), 3, 1)
fig.add_trace(go.Scatter(x=si.window_start, y=si.med, name="normal for this hour", mode="lines",
                         line=dict(color="gray", dash="dot")), 3, 1)
for r in (1, 2, 3):
    fig.add_vrect(x0=t_fail, x1=t_end, fillcolor="red", opacity=0.12, line_width=0, row=r, col=1)
for label, t, _ in rows:
    if t is not None and "Simple" not in label:
        fig.add_vline(x=t, line_dash="dash", line_color="orange" if "ALARM" not in label else "red", opacity=0.7)
        fig.add_annotation(x=t, y=1.0, yref="paper", text=label.split(" ")[0], showarrow=False, yshift=8)
fig.update_layout(height=720, legend=dict(orientation="h", y=-0.08), margin=dict(t=60))
st.plotly_chart(fig, use_container_width=True)
st.caption("Red band = the real failure. Dashed lines = the first time each warning sign appeared (icon on top).")

st.subheader("First sign of each kind")
st.dataframe(tbl, hide_index=True, use_container_width=True)
st.info("Reading this honestly: in this diary the failure messages ARE error messages, so most error signs fire "
        "right at the start rather than hours before. The early hints are the system going quiet and "
        "never-seen-before message types, and 'quiet' also happens on normal days, so it is a weak sign on its own.")
