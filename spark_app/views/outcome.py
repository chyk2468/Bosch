import streamlit as st

import ui

ui.setup("Expected Outcome (Day 1)", "Logs ingested → structured data → metrics → anomalies → findings")
o, r, m, ep, f = ui.overview(), ui.report(), ui.minutes(), ui.episodes(), ui.findings()
j, comp = ui.jobs(), ui.components()
ours = r["ours"]
alarms = int((ep.severity != "low").sum())

# ---- the 5 outcome boxes from the board, with our numbers ----
boxes = [("📥", "Logs ingested", ui.BLUE, f"{int(o['n']) / 1e6:.1f}M", "log lines · 2.8 GB"),
         ("🧩", "Structured log data", ui.PURPLE, "9", "columns · CSV + Parquet"),
         ("📈", "Key metrics & trends", ui.CYAN, f"{len(m):,}", "job-minutes measured"),
         ("🚨", "Early anomalies", ui.ORANGE, f"{alarms}", f"alarms · {(ep.severity == 'high').sum()} high"),
         ("🔎", "Findings & evidence", ui.GREEN, f"{len(f)}", "AI reports with proof")]
parts = []
for i, (icon, title, color, big, small) in enumerate(boxes):
    parts.append(f'<div class="lp-card" style="border-top:3px solid {color}">'
                 f'<div class="lp-ico" style="margin:0 auto 8px auto;background:{ui.hex_alpha(color, .16)}">{icon}</div>'
                 f'<div style="color:{color};font-size:.85rem">{title}</div>'
                 f'<div style="color:#fff;font-size:1.8rem;font-weight:600">{big}</div>'
                 f'<div style="color:{ui.MUTED};font-size:.75rem;margin-bottom:8px">{small}</div>'
                 f'<span class="lp-done">✔ done</span></div>')
    if i < len(boxes) - 1:
        parts.append('<div class="arrow">›</div>')
st.markdown('<div class="lp-flow">' + "".join(parts) + "</div>", unsafe_allow_html=True)

# ---- Day 1 checkpoint answers ----
st.markdown(f'<div class="lp-card" style="background:linear-gradient(90deg, rgba(255,90,106,.18), rgba(155,109,255,.10));">'
            f'<h4>🚩 Day 1 Checkpoint</h4><div style="color:#e6e8f0;font-size:1.05rem;font-style:italic;margin-top:6px">'
            f'“Show us how you explored the logs, what key patterns you found, and what early signals indicate risk.”'
            f'</div></div>', unsafe_allow_html=True)
st_ = dict(j.spark_status.value_counts())
silent = r["failed_with_no_problem_line_before_failure"]
q = st.columns(3)
q[0].markdown(ui.answer("🔍", "How we explored the logs", ui.BLUE, [
    "Downloaded <b>3,852 log files</b> (2.8 GB) from <b>194 Spark jobs</b>",
    "Split every line into <b>time · level · component · message</b>; removed 5.8M junk lines",
    "Grouped similar messages into <b>message types</b>",
    "Measured every job <b>minute by minute</b>: errors, task time, memory, timeouts, restarts",
    f"Used Spark's own verdict: <b>{st_.get('SUCCEEDED', 0)} succeeded, {st_.get('FAILED', 0)} failed</b>",
]), unsafe_allow_html=True)
P = ui.patterns()
rs = {x["restarted"]: x for x in P["restart"]}
mkj = P["memory_kill_jobs"]
pn = P["scripts"][0]
q[1].markdown(ui.answer("🧠", "Key patterns we found", ui.ORANGE, [
    "Real problems are rare: <b>~1 line in 2,000</b>; <b>ERROR ≠ trouble</b> (shutdown ERROR in 189/194 jobs)",
    "<b>6 kinds of trouble</b> forming a <b>chain</b>: memory/connection → worker lost → transfer fails → job aborted",
    f"<b>Restart = danger</b>: {rs[True]['failed'] / rs[True]['jobs']:.0%} of restarted jobs failed vs "
    f"{rs[False]['failed'] / rs[False]['jobs']:.0%} of the rest",
    f"<b>Memory kill = certain failure</b>: all {mkj['failed']}/{mkj['jobs']} jobs failed",
    f"<b>{pn['script']}</b> caused {pn['failed']} of {r['failed_jobs']} failures; "
    f"<b>{P['bad_days_share']:.0%}</b> of failures on just 5 days",
]) + "", unsafe_allow_html=True)
q[2].markdown(ui.answer("⚠️", "Early signals that indicate risk", ui.RED, [
    "First sign: <b>connection problems</b> (14), <b>worker lost</b> (9), <b>out of memory</b> (8)",
    "A <b>new error type</b> never seen before",
    "A job <b>restarting</b> or memory <b>suddenly running out</b>",
    f"Warned <b>{ours['failed_caught_before_failure']}/{r['failed_jobs']}</b> failures, <b>{ours['median_lead_min']:.0f} min</b> early; "
    f"<b>{ours['clean_jobs_with_alarm']}/{ours['clean_succeeded_jobs']}</b> false alarms",
    f"<b>{int(P['silent_restart']['silent_failed'])}</b> failed jobs got no alarm, but "
    f"<b>{int(P['silent_restart']['restart_before_failure'])}</b> of them restarted first: a restart catches them",
]), unsafe_allow_html=True)

st.markdown(f'<div class="lp-card" style="border-left:4px solid {ui.BLUE}"><h4>💡 Key takeaway</h4>'
            f'<div style="color:#d5d8e3;margin-top:6px">Day 1 delivers a <b>working log-analysis pipeline</b> for Spark: '
            f'clean data, per-minute metrics, 6 detectors with proof, and an AI agent that explains alarms. '
            f'Day 2 builds on it: <b>correlation</b> (which part broke first) and <b>prediction</b> (High / Medium / Low risk).'
            f'</div></div>', unsafe_allow_html=True)
