import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Log data", "Cleaned table (Milestone 1)")
lv, p = ui.level_counts(), ui.problem_lines()

c = st.columns(4)
tot = int(lv["len"].sum())
for col, name, color in zip(c, ["INFO", "WARN", "ERROR"], [ui.BLUE, ui.ORANGE, ui.RED]):
    n = int(lv.loc[lv.level == name, "len"].sum())
    ui.kpi(col, f"{n:,}", f"{name} lines", color, f"{n / tot:.3%} of all lines", icon={"INFO": "ℹ️", "WARN": "⚠️", "ERROR": "⛔"}[name])
ui.kpi(c[3], f"{p.component.nunique()}", "Components with WARN/ERROR", ui.PURPLE, "", icon="🧩")

left, right = st.columns([1, 1])
with left:
    ui.card_open("Which parts write WARN/ERROR", "Top 12 components")
    s = p.component.value_counts().head(12).sort_values()
    fig = go.Figure(go.Bar(y=s.index, x=s.values, orientation="h", marker_color=ui.ORANGE))
    st.plotly_chart(ui.fig_style(fig, 380, legend=False), width="stretch")
with right:
    ui.card_open("Most common exceptions", "From the stack traces")
    s = p.exception.dropna().str.split(":").str[0].value_counts().head(12).sort_values()
    fig = go.Figure(go.Bar(y=s.index, x=s.values, orientation="h", marker_color=ui.PURPLE))
    st.plotly_chart(ui.fig_style(fig, 380, legend=False), width="stretch")

ui.card_open("WARN / ERROR lines", "Search the cleaned logs")
q = st.text_input("Search message", placeholder="e.g. memory, Lost executor, FetchFailed")
lvl = st.multiselect("Level", ["WARN", "ERROR"], default=["WARN", "ERROR"])
v = p[p.level.isin(lvl)]
if q:
    v = v[v.message.str.contains(q, case=False, regex=False)]
st.caption(f"{len(v):,} lines")
st.dataframe(v.head(2000), hide_index=True, width="stretch")
