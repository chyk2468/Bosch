import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Day 1 summary", "Key findings, affected components, ready for Day 2")
comp = ui.components()
left, right = st.columns([1, 1.4])
with left:
    ui.card_open("Most affected components", "Problem lines inside medium/high alarms")
    c = comp.sort_values("problem_lines")
    fig = go.Figure(go.Bar(y=c.component, x=c.problem_lines, orientation="h", marker_color=ui.RED,
                           customdata=c[["alarms", "jobs"]], text=c.problem_lines,
                           hovertemplate="%{y}<br>%{x} problem lines<br>%{customdata[0]} alarms · %{customdata[1]} jobs"))
    st.plotly_chart(ui.fig_style(fig, 420, legend=False), width="stretch")
with right:
    ui.card_open("Report", "reports/spark_day1_summary.md · every number computed from the data")
    st.download_button("Download report (.md)", ui.summary_md(), "spark_day1_summary.md")
st.markdown(ui.summary_md())
