import plotly.graph_objects as go
import streamlit as st

import ui

ui.setup("Key patterns", "What separates jobs that fail from jobs that finish · all numbers from the data")
P, days = ui.patterns(), ui.pattern_days()

rs = {r["restarted"]: r for r in P["restart"]}
re_, no_ = rs[True], rs[False]
mk, mkj = P["memory_kills"], P["memory_kill_jobs"]
sr, rt = P["silent_restart"], P["restart_timing"]
pn = next((s for s in P["scripts"] if s["script"] == "pnmf4.py"), P["scripts"][0])
f5 = {r["spark_status"]: r["share_noisy"] for r in P["first5"]}

k = st.columns(4)
ui.kpi(k[0], f"{re_['failed'] / re_['jobs']:.0%}", "jobs that restarted then failed", ui.RED,
       f"vs {no_['failed'] / no_['jobs']:.0%} without a restart", icon="🔁")
ui.kpi(k[1], f"{mkj['failed']}/{mkj['jobs']}", "memory-killed jobs failed", ui.ORANGE,
       f"used {mk['used_gb']:.0f} GB, limit {mk['limit_gb']:.0f} GB", icon="💥")
ui.kpi(k[2], f"{int(sr['restart_before_failure'])}/{int(sr['silent_failed'])}", "silent failures that restarted first",
       ui.PURPLE, f"median {sr['median_min_before']:.1f} min before the crash", icon="🤫")
ui.kpi(k[3], f"{P['bad_days_share']:.0%}", "of failures on just 5 days", ui.CYAN, "failures come in bursts", icon="📅")

# ---- 1 + 2: restart and memory kill ----
a, b = st.columns(2)
with a:
    ui.card_open("① A restart is the loudest warning", "Share of jobs that failed, with and without a restart (attempt 2)")
    fig = go.Figure(go.Bar(x=["No restart", "Restarted"], y=[no_["failed"] / no_["jobs"] * 100, re_["failed"] / re_["jobs"] * 100],
                           marker_color=[ui.GREEN, ui.RED],
                           text=[f"{int(no_['failed'])} of {no_['jobs']}", f"{int(re_['failed'])} of {re_['jobs']}"]))
    fig.update_yaxes(title="% failed", range=[0, 100])
    st.plotly_chart(ui.fig_style(fig, 300, legend=False), width="stretch")
    st.caption(f"In {int(rt['restart_before_failure'])} of {int(rt['failed_restarted'])} failed jobs the restart came "
               f"before the crash (median {rt['median_min_before']:.1f} min earlier).")
with b:
    ui.card_open("② Memory kill = certain failure", "YARN stopped a worker for using too much memory")
    fig = go.Figure(go.Bar(x=["Memory used", "Memory allowed"], y=[mk["used_gb"], mk["limit_gb"]],
                           marker_color=[ui.RED, ui.BLUE], text=[f"{mk['used_gb']:.0f} GB", f"{mk['limit_gb']:.0f} GB"]))
    fig.update_yaxes(title="GB (median)")
    st.plotly_chart(ui.fig_style(fig, 300, legend=False), width="stretch")
    st.caption(f"{int(mk['kills'])} kill messages in {mkj['jobs']} jobs, and all {mkj['failed']} of those jobs failed.")

# ---- 3 + 4: silent failures and program ----
a, b = st.columns(2)
with a:
    ui.card_open("③ Silent failures die young", "Median run time and log size per group")
    js = P["job_size"]
    col = {"Failed, no warning": ui.PURPLE, "Failed, warned": ui.RED, "Succeeded": ui.GREEN, "Unknown": ui.MUTED}
    fig = go.Figure(go.Bar(x=[x["grp"] for x in js], y=[x["median_lines"] for x in js],
                           marker_color=[col.get(x["grp"], ui.BLUE) for x in js],
                           text=[f"{x['median_lines']:,.0f} lines · {x['median_min']:.0f} min" for x in js]))
    fig.update_yaxes(title="log lines (median)", type="log")
    st.plotly_chart(ui.fig_style(fig, 300, legend=False), width="stretch")
    st.caption(f"Jobs that failed with no warning wrote ~50× fewer lines: they crash at start-up, before any error "
               f"is logged. But {int(sr['restart_before_failure'])} of {int(sr['silent_failed'])} of them restarted first.")
with b:
    ui.card_open("④ One program causes most failures", "Python script found in the logs, per job")
    s = sorted(P["scripts"], key=lambda x: x["jobs"])
    fig = go.Figure()
    fig.add_bar(y=[x["script"] for x in s], x=[x["jobs"] - x["failed"] for x in s], orientation="h",
                name="finished", marker_color=ui.GREEN)
    fig.add_bar(y=[x["script"] for x in s], x=[x["failed"] for x in s], orientation="h", name="failed",
                marker_color=ui.RED)
    fig.update_layout(barmode="stack")
    st.plotly_chart(ui.fig_style(fig, 300), width="stretch")
    st.caption(f"{pn['script']} failed {pn['failed']} of {pn['jobs']} times: "
               f"{pn['failed'] / ui.report()['failed_jobs']:.0%} of all {ui.report()['failed_jobs']} failures.")

# ---- 5: bursts by day ----
ui.card_open("⑤ Failures come in bursts", "Jobs per day · red = failed")
d = days.copy()
d["ok"] = d.jobs - d.failed
fig = go.Figure()
fig.add_bar(x=d["day"], y=d["ok"], name="finished", marker_color=ui.GREEN)
fig.add_bar(x=d["day"], y=d["failed"], name="failed", marker_color=ui.RED)
fig.update_layout(barmode="stack")
st.plotly_chart(ui.fig_style(fig, 280), width="stretch")
st.caption("Worst days: " + " · ".join(f"{x['day']} ({x['failed']}/{x['jobs']} failed)" for x in P["bad_days"]) +
           ". When one job fails, the next jobs that day are at risk too.")

# ---- 6 + 7: hosts and quiet start ----
a, b = st.columns(2)
with a:
    ui.card_open("⑥ Hot machines", "Real problem lines that name a machine (shutdown noise removed)")
    h = sorted(P["hosts"], key=lambda x: x["problem_lines"])
    fig = go.Figure(go.Bar(y=[x["host"] for x in h], x=[x["problem_lines"] for x in h], orientation="h",
                           marker_color=ui.ORANGE, text=[f"{x['problem_lines']} · {x['jobs']} jobs" for x in h]))
    st.plotly_chart(ui.fig_style(fig, 280, legend=False), width="stretch")
with b:
    ui.card_open("⑦ A quiet start is not a good sign", "Jobs with any WARN/ERROR in their first 5 minutes")
    fig = go.Figure(go.Bar(x=["Failed jobs", "Succeeded jobs"],
                           y=[f5.get("FAILED", 0) * 100, f5.get("SUCCEEDED", 0) * 100],
                           marker_color=[ui.RED, ui.GREEN],
                           text=[f"{f5.get('FAILED', 0):.0%}", f"{f5.get('SUCCEEDED', 0):.0%}"]))
    fig.update_yaxes(title="% of jobs", range=[0, 100])
    st.plotly_chart(ui.fig_style(fig, 280, legend=False), width="stretch")
    st.caption("Healthy jobs log harmless warnings early. Failed jobs are often silent until they break, "
               "so counting early warnings alone would mislead.")
