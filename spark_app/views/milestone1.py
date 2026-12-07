import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Milestone 1 · Setup & Exploration", "Load the data · understand the format · find key services, events and metrics")
o, lv, w, m = ui.overview(), ui.level_counts(), ui.windows(), ui.minutes()
n = int(o["n"])
k = w[w.label == 1].assign(kinds=w.kinds.str.split(",")).explode("kinds").kinds.value_counts()

c = st.columns(3)
c[0].markdown(ui.step(1, "Load & explore the dataset", ui.BLUE, "📥", f"{n / 1e6:.1f}M", "clean log lines",
                      ["3,852 files · 2.8 GB", f"{int(o['jobs'])} jobs", f"{int(o['workers']):,} workers",
                       f"{o['t0'][:7]} → {o['t1'][:7]}"]), unsafe_allow_html=True)
c[1].markdown(ui.step(2, "Understand format & structure", ui.PURPLE, "🧩", "9", "columns in one clean table",
                      ["time", "level", "component", "message", "exception", "5.8M junk lines removed"]),
              unsafe_allow_html=True)
c[2].markdown(ui.step(3, "Key services, events & metrics", ui.GREEN, "📈", f"{int(o['comps'])}", "Spark components",
                      [f"busiest: {o['top_components'].component.iloc[0]}", f"{len(k)} kinds of trouble",
                       f"error rate {m.problems.sum() / m.lines.sum():.2%}", "task time · memory · timeouts"]),
              unsafe_allow_html=True)

left, right = st.columns([1, 1])
with left:
    ui.card_open("Busiest components (services)", "Log lines written by each part of Spark")
    t = o["top_components"].sort_values("lines")
    fig = go.Figure(go.Bar(y=t.component, x=t.lines, orientation="h", marker_color=ui.BLUE))
    st.plotly_chart(ui.fig_style(fig, 330, legend=False), width="stretch")
with right:
    ui.card_open("Log levels", "Problems are a tiny slice: 99.9% of lines are INFO")
    fig = go.Figure(go.Pie(labels=lv.level, values=lv["len"], hole=.6,
                           marker=dict(colors=[{"INFO": ui.BLUE, "WARN": ui.ORANGE, "ERROR": ui.RED}[x] for x in lv.level])))
    st.plotly_chart(ui.fig_style(fig, 330), width="stretch")

ui.card_open("Log volume over time", "Lines per day (all jobs)")
d = m.assign(day=pd.to_datetime(m.minute).dt.floor("D")).groupby("day").lines.sum().reset_index()
fig = go.Figure(go.Bar(x=d.day, y=d.lines, marker_color=ui.CYAN))
st.plotly_chart(ui.fig_style(fig, 240, legend=False), width="stretch")

ui.card_open("What the structured table looks like", "Raw message and the shortened message side by side")
st.dataframe(o["sample"], hide_index=True, width="stretch")
