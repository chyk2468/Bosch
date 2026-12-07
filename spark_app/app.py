"""LogPulse Spark dashboard. Run from the logpulse folder:  uv run streamlit run spark_app/app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
st.set_page_config(page_title="LogPulse · Spark", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

import ui  # noqa: E402

ui.sidebar_brand()
pages = {
    "Main menu": [
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
        st.Page("views/milestone1.py", title="Milestone 1", icon=":material/travel_explore:"),
        st.Page("views/milestone2.py", title="Milestone 2", icon=":material/troubleshoot:"),
        st.Page("views/outcome.py", title="Expected outcome (Day 1)", icon=":material/flag:"),
        st.Page("views/patterns.py", title="Key patterns", icon=":material/insights:"),
        st.Page("views/anomalies.py", title="Anomalies", icon=":material/warning:"),
        st.Page("views/early_warning.py", title="Early warning", icon=":material/notifications_active:"),
        st.Page("views/jobs.py", title="Job explorer", icon=":material/timeline:"),
        st.Page("views/data.py", title="Log data", icon=":material/table_view:"),
        st.Page("views/summary.py", title="Day 1 summary", icon=":material/summarize:"),
    ]
}
st.navigation(pages).run()
