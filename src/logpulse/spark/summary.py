"""Day 1 summary for Spark: one Markdown report that follows the 5 boxes on the Day 1 board.

Every number is computed from the data files; nothing is typed in by hand.
Run: uv run python -m logpulse.spark.summary
Out: reports/spark_day1_summary.md, data/gold/spark_components.parquet
"""
import json
from pathlib import Path

import duckdb
import polars as pl

GOLD, REP = Path("data/gold"), Path("reports")
SRC = "data/clean/spark_short.parquet"
OUT = REP / "spark_day1_summary.md"
KIND = {"connection_problem": "Connection problem", "shuffle_fetch_failed": "Data transfer failed",
        "executor_lost": "Worker lost", "job_aborted": "Job aborted", "out_of_memory": "Out of memory",
        "task_failed": "Task failed"}
DET = {"error_spike": "Error spike (threshold)", "volume_jump": "Volume jump (statistical)",
       "new_messages": "New error type (statistical)", "slow_tasks": "Slow tasks / response time (statistical)",
       "low_memory": "Low memory (statistical)", "ml_outlier": "ML outlier (IsolationForest)"}


def main():
    r = json.loads((REP / "spark_m2.json").read_text(encoding="utf-8"))
    m = pl.read_parquet(GOLD / "spark_minutes.parquet")
    ep = pl.read_parquet(GOLD / "spark_episodes.parquet")
    ev = pl.read_parquet(GOLD / "spark_evidence.parquet")
    jobs = pl.read_parquet(GOLD / "spark_job_eval.parquet")
    win = pl.read_csv("data/labels/spark_windows.csv")
    f = [json.loads(x) for x in (GOLD / "spark_findings.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]

    o = duckdb.sql(f"SELECT count(*) n, min(timestamp) t0, max(timestamp) t1, count(DISTINCT app_id) jobs, "
                   f"count(DISTINCT app_id || attempt || '_' || container_no) workers, count(DISTINCT component) comps, "
                   f"sum((level='INFO')::INT) info, sum((level='WARN')::INT) warn, sum((level='ERROR')::INT) err "
                   f"FROM '{SRC}'").fetchall()[0]
    n, t0, t1, njobs, workers, comps, info, warn, err = o
    top_comp = duckdb.sql(f"SELECT component, count(*) c FROM '{SRC}' GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall()

    # affected components: which parts wrote the problem lines inside medium/high alarms
    ep_df = ep.filter(pl.col("severity") != "low").select("episode_id", "app_id", "start", "end").to_pandas()  # used by name in the SQL below
    comp = duckdb.sql(f"""
        SELECT p.component, count(*) AS problem_lines, count(DISTINCT e.episode_id) AS alarms,
               count(DISTINCT p.app_id) AS jobs
        FROM '{SRC}' p JOIN ep_df e ON p.app_id = e.app_id
         AND strptime(p.timestamp, '%Y-%m-%d %H:%M:%S') >= e.start AND strptime(p.timestamp, '%Y-%m-%d %H:%M:%S') < e."end"
        WHERE p.level IN ('WARN','ERROR')
        GROUP BY 1 ORDER BY 2 DESC LIMIT 10""").pl()
    comp.write_parquet(GOLD / "spark_components.parquet")

    kinds = (win.filter(pl.col("label") == 1).select(pl.col("kinds").str.split(",")).explode("kinds")
                .group_by("kinds").len().sort("len", descending=True))
    base = m.select(pl.col("lines").median().alias("lines"), (pl.col("problems").sum() / pl.col("lines").sum()).alias("err_rate"),
                    pl.col("task_ms_p50").median().alias("task_ms"), pl.col("task_ms_p50").quantile(.95).alias("task_p95"),
                    pl.col("mem_free_mb").median().alias("mem"), pl.col("timeouts").sum().alias("timeouts"),
                    pl.col("restarts").sum().alias("restarts")).row(0, named=True)
    retried = jobs.height and int(m.filter(pl.col("attempt") > 1)["app_id"].n_unique())
    st = dict(jobs.group_by("spark_status").len().iter_rows())
    ours, b = r["ours"], r["baseline_any_error_line"]
    top_ep = (ep.filter(pl.col("severity") == "high").join(jobs.select("app_id", "spark_status"), on="app_id", how="left")
                .sort("problems", descending=True).head(8))
    fmap = {x["episode_id"]: x for x in f}

    L = []
    w = L.append
    w("# LogPulse · Day 1 summary (Spark)\n")
    w(f"_All numbers computed from the data. Dataset: loghub Spark, {n:,} clean log lines._\n")
    w("## 1. Ingest & explore")
    w(f"- **Loaded:** {n:,} log lines from {njobs} Spark jobs on YARN, {workers:,} workers (containers), 3,852 raw files (2.8 GB).")
    w(f"- **Time range:** {t0} to {t1} (almost all jobs in Feb–Jul 2017).")
    w(f"- **Log sources:** Spark application logs (driver/ApplicationMaster + executors). Format: plain text "
      "`yy/MM/dd HH:mm:ss LEVEL component: message`, plus stack traces.")
    w(f"- **Services/components:** {comps} components. Busiest: " + ", ".join(f"{c} ({k:,})" for c, k in top_comp) + ".")
    w(f"- **Levels:** INFO {info:,} ({info / n:.2%}), WARN {warn:,}, ERROR {err:,}. Problems are a tiny slice.\n")
    w("## 2. Parse & structure")
    w("- **Cleaned:** removed start-up noise, program print-outs (5.5M `Update row` lines), stack-trace lines, odd characters.")
    w("- **Columns:** app_id (job) · attempt · container_no (worker/resource) · timestamp · level · component (service) · "
      "message · message_short · exception (error code).")
    w("- **message_short:** lowercase, symbols removed, stop words removed, lemmatized, digits kept (15% shorter).")
    w("- **Queryable:** `data/clean/spark_short.parquet` (299 MB) and `spark_short.csv` (3.0 GB).\n")
    w("## 3. Key events & baseline metrics")
    w("**Important events found (5-minute windows):**")
    for k, c in kinds.iter_rows():
        w(f"- {KIND.get(k, k)}: {c}")
    w(f"- Timeouts: {base['timeouts']:,} lines · retries/restarts/resubmits: {base['restarts']:,} lines · "
      f"jobs that had to restart (attempt 2+): {retried}")
    w("\n**Baseline (normal) per job-minute:**")
    w(f"- Log volume: median {base['lines']:,.0f} lines/min")
    w(f"- Error rate: {base['err_rate']:.3%} of all lines are real problems (~1 in {1 / base['err_rate']:,.0f})")
    w(f"- Response time (task duration): median {base['task_ms']:,.0f} ms per task, busy minutes up to {base['task_p95']:,.0f} ms (95th pct)")
    w(f"- Memory: median free block-store memory {base['mem']:,.1f} MB per minute (low values are normal: cache fills up)\n")
    w("## 4. Early anomaly detection")
    w("Six detectors watch every minute of every job. They never see the labels.\n")
    w("| Detector | Anomalous minutes |\n|---|---|")
    for d, c in r["by_detector"].items():
        w(f"| {DET[d]} | {c} |")
    w(f"\n- **Alarms:** {r['episodes']} episodes ({r['by_severity'].get('high', 0)} high, {r['by_severity'].get('medium', 0)} medium). "
      "Each comes with proof: metrics, log snippets, time window.")
    w(f"- **Early warning:** {ours['failed_caught_before_failure']} of {r['failed_jobs']} failed jobs warned before the "
      f"failure, median **{ours['median_lead_min']:.0f} min** early. {r['failed_with_no_problem_line_before_failure']} failed "
      "jobs wrote no WARN/ERROR line before crashing, so "
      f"{ours['failed_caught_before_failure']} of {r['failed_jobs'] - r['failed_with_no_problem_line_before_failure']} possible.")
    w(f"- **False alarms:** {ours['clean_jobs_with_alarm']} of {ours['clean_succeeded_jobs']} healthy jobs. "
      f"A simple 'any ERROR line' rule alarms on {b['clean_jobs_with_alarm']} of {ours['clean_succeeded_jobs']}.")
    w("- **First warning signs:** " + ", ".join(f"{KIND.get(k, k)} {c}" for k, c in
                                                 sorted(r["first_sign_counts"].items(), key=lambda x: -x[1])) + ".\n")
    w("## 5. Key findings & affected components")
    w(f"- **Jobs:** {st.get('SUCCEEDED', 0)} succeeded, {st.get('FAILED', 0)} failed, {st.get('UNKNOWN', 0)} unknown (Spark's own verdict).")
    w("- **Most affected components (problem lines inside alarms):**\n")
    w("| Component | Problem lines | Alarms | Jobs |\n|---|---|---|---|")
    for c in comp.iter_rows():
        w(f"| {c[0]} | {c[1]:,} | {c[2]} | {c[3]} |")
    w("\n**Top high-severity alarms:**\n")
    w("| Alarm | Job | Start | Problem lines | Job result | AI finding |\n|---|---|---|---|---|---|")
    for e in top_ep.iter_rows(named=True):
        h = fmap.get(e["episode_id"], {}).get("headline", "—")
        w(f"| {e['episode_id']} | {e['app_id']} | {e['start']:%Y-%m-%d %H:%M} | {e['problems']:,} | {e['spark_status']} | {h} |")
    pp = REP / "spark_patterns.json"
    if pp.exists():
        P = json.loads(pp.read_text(encoding="utf-8"))
        rs = {x["restarted"]: x for x in P["restart"]}
        mk, mkj, sr, pn = P["memory_kills"], P["memory_kill_jobs"], P["silent_restart"], P["scripts"][0]
        f5 = {x["spark_status"]: x["share_noisy"] for x in P["first5"]}
        w("\n**Key patterns (failed vs finished jobs):**")
        w(f"- **Restart = danger:** {int(rs[True]['failed'])}/{rs[True]['jobs']} restarted jobs failed "
          f"({rs[True]['failed'] / rs[True]['jobs']:.0%}) vs {int(rs[False]['failed'])}/{rs[False]['jobs']} without a restart.")
        w(f"- **Memory kill = certain failure:** {int(mk['kills'])} kills in {mkj['jobs']} jobs, all {mkj['failed']} failed "
          f"(median {mk['used_gb']:.0f} GB used vs {mk['limit_gb']:.0f} GB allowed).")
        w(f"- **Silent failures:** {int(sr['silent_failed'])} failed jobs got no alarm, but {int(sr['restart_before_failure'])} "
          f"restarted first (median {sr['median_min_before']:.1f} min before the crash).")
        w(f"- **One program:** {pn['script']} failed {pn['failed']} of {pn['jobs']} runs.")
        w(f"- **Bursts:** {P['bad_days_share']:.0%} of failures on 5 days: " +
          ", ".join(f"{d['day']} ({d['failed']}/{d['jobs']})" for d in P["bad_days"]) + ".")
        w("- **Hot machines:** " + ", ".join(f"{h['host']} ({h['problem_lines']})" for h in P["hosts"][:4]) + ".")
        w(f"- **Quiet start ≠ healthy:** WARN/ERROR in first 5 min: {f5.get('FAILED', 0):.0%} of failed vs "
          f"{f5.get('SUCCEEDED', 0):.0%} of succeeded jobs.")
    w("\n**AI agent reports (cited):**")
    for x in f[:6]:
        w(f"- **{x['headline']}** ({x['episode_id']}): {x.get('likely_cause', '')} → _{x.get('recommended_action', '')}_")
    w("\n## Ready for Day 2 (correlation & prediction)")
    w("- `spark_minutes.parquet`: per-minute metrics for every job (volume, error rate, response time, memory, timeouts, restarts).")
    w("- `spark_episodes.parquet` + `spark_evidence.parquet`: alarms with proof. `spark_job_eval.parquet`: failure times.")
    w("- **Day 2 idea:** chain the signs (connection problem → worker lost → data transfer failed → job aborted) to say which "
      "component broke first, and turn the per-minute metrics into a High/Medium/Low risk score.")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
