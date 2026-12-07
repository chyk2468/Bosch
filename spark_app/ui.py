"""Shared look (dark admin style) and data loaders for the Spark dashboard."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import duckdb
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
GOLD, LABELS, CLEAN = ROOT / "data/gold", ROOT / "data/labels", ROOT / "data/clean"

BG, CARD, LINE, MUTED, TEXT = "#0b0d12", "#171a23", "#262a36", "#7a8099", "#ffffff"
BLUE, PURPLE, GREEN, RED, ORANGE, CYAN = "#2f8cff", "#9b6dff", "#1fd286", "#ff5a6a", "#ffb547", "#3ccfcf"
KIND_LABEL = {"connection_problem": "Connection", "shuffle_fetch_failed": "Data transfer", "executor_lost": "Worker lost",
              "job_aborted": "Job aborted", "out_of_memory": "Out of memory", "task_failed": "Task failed"}
SEV_COLOR = {"high": RED, "medium": ORANGE, "low": BLUE}
DET_LABEL = {"error_spike": "Error spike", "volume_jump": "Volume jump", "new_messages": "New error type",
             "slow_tasks": "Slow tasks", "low_memory": "Low memory", "ml_outlier": "ML outlier"}
DET_COLOR = {"error_spike": RED, "volume_jump": CYAN, "new_messages": ORANGE, "slow_tasks": BLUE,
             "low_memory": GREEN, "ml_outlier": PURPLE}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Rubik:wght@400;500;600;700&display=swap');
html, body, .stApp, [class*="css"], h1,h2,h3,h4,h5,p,label,li {{ font-family:'Rubik','Segoe UI',sans-serif !important; }}
.stApp {{ background: radial-gradient(1200px 600px at 80% -10%, rgba(47,140,255,.10), transparent 60%),
                     radial-gradient(900px 500px at -10% 110%, rgba(155,109,255,.08), transparent 60%), {BG}; }}
[data-testid="stSidebar"] {{ background:#10131b; border-right:1px solid {LINE}; }}
[data-testid="stSidebarContent"] {{ display:flex; flex-direction:column; }}
[data-testid="stSidebarHeader"] {{ order:-2; }}
[data-testid="stSidebarUserContent"] {{ order:-1; padding-top:0; padding-bottom:0; }}
[data-testid="stSidebarNavLink"] {{ border-radius:8px; margin:2px 0; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background:linear-gradient(90deg, rgba(47,140,255,.25), rgba(47,140,255,.04));
  border-left:3px solid {BLUE}; }}
[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:1.4rem; max-width:1480px; }}
.lp-top {{ display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:20px; }}
.lp-top h1 {{ font-size:1.7rem; color:{TEXT}; margin:0; font-weight:600; letter-spacing:-.3px; padding:0; }}
.lp-top .sub {{ color:{MUTED}; font-size:.9rem; margin-top:2px; }}
.lp-chip {{ display:inline-block; padding:5px 12px; border-radius:999px; font-size:.78rem; color:#cfd3e0;
  background:rgba(255,255,255,.05); border:1px solid {LINE}; margin-left:6px; }}
.lp-chip b {{ color:#fff; font-weight:500; }}
.lp-card {{ background:linear-gradient(180deg, #1a1e29, {CARD}); border:1px solid {LINE}; border-radius:14px;
  padding:18px 20px; margin-bottom:16px; box-shadow:0 6px 24px rgba(0,0,0,.35); transition:transform .15s, border-color .15s; }}
.lp-card:hover {{ transform:translateY(-2px); border-color:#34394a; }}
.lp-card h4 {{ color:{TEXT}; font-size:1.02rem; font-weight:500; margin:0; padding:0; }}
.lp-card .sub {{ color:{MUTED}; font-size:.8rem; margin-top:2px; }}
.lp-head {{ border-radius:14px 14px 0 0 !important; border-bottom:none !important; margin-bottom:0 !important;
  padding-bottom:4px !important; box-shadow:none !important; }}
.lp-head:hover {{ transform:none; }}
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {{ background:{CARD}; border:1px solid {LINE}; border-top:none;
  border-radius:0 0 14px 14px; padding:4px 12px 12px 12px; margin-top:-1rem; box-shadow:0 6px 24px rgba(0,0,0,.35); }}
.lp-kpi {{ display:flex; gap:14px; align-items:flex-start; }}
.lp-ico {{ width:44px; height:44px; border-radius:12px; display:flex; align-items:center; justify-content:center;
  font-size:1.25rem; flex-shrink:0; }}
.lp-kpi .v {{ color:{TEXT}; font-size:1.75rem; font-weight:600; line-height:1.05; letter-spacing:-.5px; }}
.lp-kpi .l {{ color:#cfd3e0; font-size:.85rem; margin-top:4px; }}
.lp-kpi .d {{ color:{MUTED}; font-size:.75rem; margin-top:3px; }}
.lp-pill {{ display:inline-block; padding:3px 11px; border-radius:999px; font-size:.75rem; color:#fff; margin:2px 4px 2px 0; }}
.lp-tag {{ display:inline-block; padding:3px 10px; border-radius:999px; font-size:.75rem; margin:3px 4px 0 0;
  background:rgba(255,255,255,.05); color:#cfd3e0; border:1px solid {LINE}; }}
.lp-brand {{ display:flex; align-items:center; gap:10px; font-size:1.3rem; font-weight:700; color:#fff; padding:6px 0 14px 0; }}
.lp-brand .logo {{ width:36px; height:36px; border-radius:10px; display:flex; align-items:center; justify-content:center;
  background:linear-gradient(135deg, {BLUE}, {PURPLE}); font-size:1.1rem; box-shadow:0 4px 14px rgba(47,140,255,.4); }}
.lp-brand small {{ display:block; color:{MUTED}; font-size:.72rem; font-weight:400; margin-top:-2px; }}
.lp-ev {{ background:#0f121a; border:1px solid {LINE}; border-left:3px solid {BLUE}; padding:9px 12px; margin:7px 0;
  font-family:Consolas,monospace; font-size:.78rem; color:#c9cbd4; border-radius:8px; white-space:pre-wrap; word-break:break-word; }}
div[data-testid="stMetric"] {{ background:linear-gradient(180deg, #1a1e29, {CARD}); border:1px solid {LINE};
  padding:14px 18px; border-radius:14px; }}
div[data-testid="stMetricValue"] {{ font-weight:600; }}
.stSelectbox label, .stMultiSelect label, .stRadio label, .stTextInput label {{ color:{MUTED} !important; }}
.lp-step {{ min-height:250px; position:relative; overflow:hidden; }}
.lp-step .num {{ position:absolute; right:14px; top:4px; font-size:4.5rem; font-weight:700; color:rgba(255,255,255,.04); }}
.lp-step .big {{ font-size:2.2rem; font-weight:600; color:#fff; margin-top:14px; line-height:1; }}
.lp-step .bl {{ color:{MUTED}; font-size:.8rem; margin:4px 0 10px 0; }}
.lp-done {{ color:{GREEN}; font-size:.75rem; font-weight:500; background:rgba(31,210,134,.12); padding:3px 10px;
  border-radius:999px; }}
.lp-flow {{ display:flex; align-items:stretch; gap:10px; margin-bottom:18px; }}
.lp-flow .lp-card {{ flex:1; margin:0; text-align:center; }}
.lp-flow .arrow {{ display:flex; align-items:center; color:{MUTED}; font-size:1.6rem; }}
.lp-ans li {{ color:#d5d8e3; font-size:.88rem; margin:6px 0; line-height:1.45; }}
.lp-ans li b {{ color:#fff; }}
</style>
"""


def setup(title: str, sub: str = "Spark logs"):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f'<div class="lp-top"><div><h1>{title}</h1><div class="sub">{sub}</div></div>'
                f'<div><span class="lp-chip">🗂 <b>Spark</b> · 194 jobs</span>'
                f'<span class="lp-chip">📅 Sep 2015 – Jul 2017</span><span class="lp-chip">🤖 AI agent on</span></div></div>',
                unsafe_allow_html=True)


def sidebar_brand():
    st.sidebar.markdown('<div class="lp-brand"><div class="logo">⚡</div><div>LogPulse'
                        '<small>Predictive Incident Intelligence</small></div></div>', unsafe_allow_html=True)


def fig_style(fig: go.Figure, h: int = 320, legend: bool = True) -> go.Figure:
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      height=h, margin=dict(l=10, r=10, t=10, b=10), font=dict(color=MUTED, size=11, family="Rubik"),
                      showlegend=legend, barcornerradius=6, hoverlabel=dict(bgcolor="#11141c", bordercolor=LINE),
                      legend=dict(orientation="h", y=1.12, x=1, xanchor="right", bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(gridcolor="rgba(255,255,255,.04)", zeroline=False, showline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.05)", zeroline=False, showline=False)
    return fig


def sparkline(values, color: str) -> go.Figure:
    fig = go.Figure(go.Scatter(y=list(values), mode="lines", line=dict(color=color, width=2, shape="spline"),
                               fill="tozeroy", fillcolor=hex_alpha(color, .15)))
    fig.update_layout(height=50, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def hex_alpha(h: str, a: float) -> str:
    h = h.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def kpi(col, value: str, label: str, color: str, detail: str = "", spark=None, icon: str = "📊"):
    with col:
        head = "lp-head" if spark is not None else ""
        st.markdown(f'<div class="lp-card {head}"><div class="lp-kpi">'
                    f'<div class="lp-ico" style="background:{hex_alpha(color, .16)};color:{color}">{icon}</div>'
                    f'<div><div class="v">{value}</div><div class="l">{label}</div><div class="d">{detail}</div></div>'
                    f'</div></div>', unsafe_allow_html=True)
        if spark is not None:
            st.plotly_chart(sparkline(spark, color), width="stretch", config={"displayModeBar": False},
                            key=f"spark_{label}")


def card_open(title: str, sub: str = ""):
    st.markdown(f'<div class="lp-card lp-head"><h4>{title}</h4><div class="sub">{sub}</div></div>',
                unsafe_allow_html=True)


def pill(text: str, color: str) -> str:
    return f'<span class="lp-pill" style="background:{color}">{text}</span>'


def step(n: int, title: str, color: str, icon: str, big: str, big_label: str, tags: list[str]) -> str:
    """A milestone task card: icon, title, one big number, a few short tags."""
    t = "".join(f'<span class="lp-tag">{x}</span>' for x in tags)
    return (f'<div class="lp-card lp-step" style="border-top:3px solid {color}"><div class="num">{n}</div>'
            f'<div style="display:flex;align-items:center;gap:12px">'
            f'<div class="lp-ico" style="background:{hex_alpha(color, .16)};color:{color}">{icon}</div>'
            f'<div><h4>{title}</h4><span class="lp-done">✔ done</span></div></div>'
            f'<div class="big">{big}</div><div class="bl">{big_label}</div>{t}</div>')


def answer(icon: str, title: str, color: str, lines: list[str]) -> str:
    items = "".join(f"<li>{x}</li>" for x in lines)
    return (f'<div class="lp-card lp-ans" style="min-height:330px;border-top:3px solid {color}">'
            f'<div style="display:flex;align-items:center;gap:12px">'
            f'<div class="lp-ico" style="background:{hex_alpha(color, .16)};color:{color}">{icon}</div>'
            f'<h4>{title}</h4></div><ul style="padding-left:18px;margin-top:10px">{items}</ul></div>')


# ---------- data ----------
@st.cache_data
def minutes() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "spark_minutes.parquet")


@st.cache_data
def episodes() -> pd.DataFrame:
    ep = pd.read_parquet(GOLD / "spark_episodes.parquet")
    ep["detectors"] = ep["detectors"].apply(list)
    return ep


@st.cache_data
def evidence() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "spark_evidence.parquet")


@st.cache_data
def jobs() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "spark_job_eval.parquet")


@st.cache_data
def windows() -> pd.DataFrame:
    return pd.read_csv(LABELS / "spark_windows.csv")


@st.cache_data
def report() -> dict:
    return json.loads((ROOT / "reports/spark_m2.json").read_text(encoding="utf-8"))


@st.cache_data
def patterns() -> dict:
    return json.loads((ROOT / "reports/spark_patterns.json").read_text(encoding="utf-8"))


@st.cache_data
def pattern_days() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "spark_pattern_days.parquet")


@st.cache_data
def findings() -> dict:
    p = GOLD / "spark_findings.jsonl"
    out = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                f = json.loads(line)
                out[f["episode_id"]] = f
    return out


@st.cache_data
def problem_lines() -> pd.DataFrame:
    f = (CLEAN / "spark_short.parquet").as_posix()
    return duckdb.sql(f"SELECT app_id, attempt, container_no, timestamp, level, component, message, exception "
                      f"FROM '{f}' WHERE level IN ('WARN','ERROR')").df()


@st.cache_data
def level_counts() -> pd.DataFrame:
    f = (CLEAN / "spark_short.parquet").as_posix()
    return duckdb.sql(f"SELECT level, count(*) AS len FROM '{f}' GROUP BY level").df()


@st.cache_data
def components() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "spark_components.parquet")


def summary_md() -> str:
    return (ROOT / "reports/spark_day1_summary.md").read_text(encoding="utf-8")


@st.cache_data
def overview() -> dict:
    """Dataset facts for Milestone 1 (one scan of the clean table)."""
    f = (CLEAN / "spark_short.parquet").as_posix()
    r = duckdb.sql(f"SELECT count(*) n, min(timestamp) t0, max(timestamp) t1, count(DISTINCT app_id) jobs, "
                   f"count(DISTINCT app_id || '_' || attempt || '_' || container_no) workers, "
                   f"count(DISTINCT component) comps FROM '{f}'").df().iloc[0].to_dict()
    r["top_components"] = duckdb.sql(f"SELECT component, count(*) AS lines FROM '{f}' "
                                     f"GROUP BY 1 ORDER BY 2 DESC LIMIT 10").df()
    cols = "app_id, attempt, container_no, timestamp, level, component, message, message_short"
    r["sample"] = duckdb.sql(f"(SELECT {cols} FROM '{f}' LIMIT 4) UNION ALL "
                             f"(SELECT {cols} FROM '{f}' WHERE level IN ('WARN','ERROR') AND exception IS NOT NULL "
                             f"LIMIT 3)").df()
    return r
