"""Day 1 on Spark: per-minute baseline metrics, 6 anomaly detectors, episodes with evidence, early-warning check.

Baseline metrics per job per minute: log volume, WARN/ERROR, error rate, response time (task duration),
free memory, timeouts, restarts/retries, active workers, message types.

Detectors never see the labels (they are only used afterwards to score us):
  error_spike   threshold    >= 3 problem lines in a minute (WARN/ERROR, known-harmless shutdown lines excluded)
  volume_jump   statistical  log volume far from this job's own normal (robust z-score, |z| >= 4)
  new_messages  statistical  a WARN/ERROR message type never seen in any earlier job
  slow_tasks    statistical  task response time far above this job's normal (robust z >= 3, >= 3 tasks)
  low_memory    statistical  free memory drops under 1 MB in a job that normally has > 100 MB free
  ml_outlier    ML           IsolationForest on the minute's metrics (2% most unusual)

Run: uv run python -m logpulse.spark.detect
In:  data/clean/spark_short.parquet, data/labels/spark_jobs.csv
Out: data/gold/spark_minutes.parquet, spark_episodes.parquet, spark_evidence.parquet, reports/spark_m2.json
"""
import json
from pathlib import Path

import numpy as np
import polars as pl
from sklearn.ensemble import IsolationForest

from logpulse.spark.label import RULES, HARMLESS

SRC = Path("data/clean/spark_short.parquet")
JOBS = Path("data/labels/spark_jobs.csv")
GOLD = Path("data/gold")
REPORT = Path("reports/spark_m2.json")
FEATURES = ["lines_log", "warn", "error", "problems", "containers", "templates", "new_templates", "tasks_done_log"]
DET = ["error_spike", "volume_jump", "new_messages", "slow_tasks", "low_memory", "ml_outlier"]


def robust_z(col: str) -> pl.Expr:
    med = pl.col(col).median().over("app_id")
    return (pl.col(col) - med) / (1.4826 * (pl.col(col) - med).abs().median().over("app_id") + 0.25)


def scan() -> pl.LazyFrame:
    return pl.scan_parquet(SRC).with_columns(
        pl.col("timestamp").str.to_datetime("%Y-%m-%d %H:%M:%S").alias("ts"),
        pl.col("message_short").str.replace_all(r"\d[\d.]*", "<n>").alias("template"),
        (pl.col("level").is_in(["WARN", "ERROR"]) & ~pl.col("message").str.contains("(?i)" + HARMLESS)).alias("is_problem"),
        pl.col("message").str.extract(r"Finished task .* in (\d+) ms").cast(pl.Float64).alias("task_ms"),
        (pl.col("message").str.extract(r"free ([\d.]+) [KMG]B\)").cast(pl.Float64)
         * pl.col("message").str.extract(r"free [\d.]+ ([KMG])B\)").replace_strict({"K": 1 / 1024, "M": 1.0, "G": 1024.0},
                                                                                default=None)).alias("mem_free_mb"),
        pl.col("message").str.contains(r"(?i)timed out|timeout|quiet for").alias("is_timeout"),
        pl.col("message").str.contains(r"(?i)resubmit|retrying|restart").alias("is_restart"))


def minute_metrics(lf: pl.LazyFrame) -> pl.DataFrame:
    lf = lf.with_columns(pl.col("ts").dt.truncate("1m").alias("minute"))
    job_start = lf.group_by("app_id").agg(pl.col("ts").min().alias("job_start"))
    # a template is "new" in the job where it first appears, if that is not one of the first 5 jobs
    first = (lf.join(job_start, on="app_id").group_by("template")
               .agg(pl.col("job_start").min().alias("t_first_job"),
                    pl.col("app_id").sort_by("job_start").first().alias("first_app")))
    early_jobs = job_start.sort("job_start").head(5).select("app_id")
    m = (lf.join(first, on="template")
           .with_columns(((pl.col("app_id") == pl.col("first_app")) & pl.col("is_problem")
                          & ~pl.col("app_id").is_in(early_jobs.collect()["app_id"].implode())).alias("is_new"))
           .group_by("app_id", "minute")
           .agg(pl.len().alias("lines"),
                (pl.col("level") == "WARN").sum().alias("warn"),
                (pl.col("level") == "ERROR").sum().alias("error"),
                pl.col("is_problem").sum().alias("problems"),
                (pl.col("attempt").cast(pl.Utf8) + "_" + pl.col("container_no").cast(pl.Utf8)).n_unique().alias("containers"),
                pl.col("template").n_unique().alias("templates"),
                pl.col("template").filter(pl.col("is_new")).n_unique().alias("new_templates"),
                pl.col("message_short").str.starts_with("finish task").sum().alias("tasks_done"),
                pl.col("attempt").max().alias("attempt"),
                pl.col("task_ms").drop_nulls().len().alias("tasks_timed"),
                pl.col("task_ms").median().alias("task_ms_p50"),
                pl.col("task_ms").max().alias("task_ms_max"),
                pl.col("mem_free_mb").min().alias("mem_free_mb"),
                pl.col("is_timeout").sum().alias("timeouts"),
                pl.col("is_restart").sum().alias("restarts"))
           .sort("app_id", "minute").collect())
    return m.with_columns(pl.col("lines").log1p().alias("lines_log"), pl.col("tasks_done").log1p().alias("tasks_done_log"),
                          (pl.col("problems") / pl.col("lines")).alias("error_rate"))


def run_detectors(m: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    spike_t = 3
    m = m.with_columns(robust_z("lines_log").alias("volume_z"),
                       pl.col("task_ms_p50").log1p().alias("_t"))
    m = m.with_columns(robust_z("_t").alias("latency_z"),
                       pl.col("mem_free_mb").median().over("app_id").alias("_mem_normal")).drop("_t")
    iso = IsolationForest(n_estimators=200, contamination=0.02, random_state=0).fit(m.select(FEATURES).to_numpy())
    m = m.with_columns(pl.Series("ml_score", -iso.score_samples(m.select(FEATURES).to_numpy())),
                       pl.Series("ml_flag", iso.predict(m.select(FEATURES).to_numpy()) == -1))
    m = m.with_columns(
        (pl.col("problems") >= spike_t).alias("error_spike"),
        (pl.col("volume_z").abs() >= 4).alias("volume_jump"),
        (pl.col("new_templates") >= 1).alias("new_messages"),
        ((pl.col("latency_z") >= 3) & (pl.col("tasks_timed") >= 3)).fill_null(False).alias("slow_tasks"),
        ((pl.col("mem_free_mb") < 1) & (pl.col("_mem_normal") > 100)).fill_null(False).alias("low_memory"),
        pl.col("ml_flag").alias("ml_outlier"))
    m = m.with_columns(pl.sum_horizontal([pl.col(d).cast(pl.Int8) for d in DET]).alias("n_detectors"))
    return m.drop("ml_flag", "_mem_normal"), {"error_spike_threshold": spike_t, "volume_z": 4, "new_templates": 1,
                                              "latency_z": 3, "low_memory": "< 1 MB free when job normally has > 100 MB", "iforest_contamination": 0.02}


def episodes(m: pl.DataFrame) -> pl.DataFrame:
    det = DET
    a = m.filter(pl.col("n_detectors") > 0).sort("app_id", "minute")
    a = a.with_columns(((pl.col("minute").diff().over("app_id") != pl.duration(minutes=1))
                        .fill_null(True)).cum_sum().alias("ep"))
    ep = (a.group_by("app_id", "ep").agg(
            pl.col("minute").min().alias("start"), (pl.col("minute").max() + pl.duration(minutes=1)).alias("end"),
            pl.len().alias("minutes"), pl.col("warn").sum(), pl.col("error").sum(), pl.col("lines").sum(),
            pl.col("problems").sum(), pl.col("new_templates").sum(), pl.col("n_detectors").max().alias("max_detectors"),
            pl.col("ml_score").max(), pl.col("volume_z").abs().max().alias("max_volume_z"),
            pl.col("task_ms_max").max(), pl.col("mem_free_mb").min(), pl.col("timeouts").sum(), pl.col("restarts").sum(),
            *[pl.col(d).any() for d in det])
          .with_columns(pl.concat_list([pl.when(pl.col(d)).then(pl.lit(d)) for d in det]).list.drop_nulls().alias("detectors"))
          .with_columns(pl.when((pl.col("max_detectors") >= 3) | (pl.col("error_spike") & (pl.col("max_detectors") >= 2))).then(pl.lit("high"))
                          .when((pl.col("max_detectors") >= 2) | pl.col("error_spike")).then(pl.lit("medium"))
                          .otherwise(pl.lit("low")).alias("severity"))
          .sort("start"))
    ep = ep.with_columns(pl.format("SP-{}", pl.int_range(1, ep.height + 1).cast(pl.Utf8).str.zfill(4)).alias("episode_id"))
    return ep.drop("ep", *det)


def tag(lf: pl.LazyFrame) -> pl.LazyFrame:
    """Trouble kind for WARN/ERROR lines (same rules as the labeller): evidence only, not detection."""
    msg, kind = pl.col("message"), pl.lit(None, dtype=pl.Utf8)
    for name, pat in reversed(RULES.items()):
        kind = pl.when(msg.str.contains("(?i)" + pat)).then(pl.lit(name)).otherwise(kind)
    return (lf.filter(pl.col("level").is_in(["WARN", "ERROR"]))
              .with_columns(pl.when(msg.str.contains("(?i)" + HARMLESS)).then(pl.lit("harmless"))
                              .otherwise(kind).fill_null("other").alias("kind")))


def evidence(ep: pl.DataFrame, lf: pl.LazyFrame, m: pl.DataFrame) -> pl.DataFrame:
    probs = (tag(lf).select("app_id", "ts", "attempt", "container_no", "level", "component", "message",
                            "exception", "template", "kind").collect())
    win = ep.select("episode_id", "app_id", "start", "end")
    hits = (probs.join(win, on="app_id")
                 .filter((pl.col("ts") >= pl.col("start") - pl.duration(minutes=2)) & (pl.col("ts") < pl.col("end"))))
    rows = []
    for r in ep.iter_rows(named=True):
        eid = r["episode_id"]
        mem = "-" if r["mem_free_mb"] is None else f"{r['mem_free_mb']:,.1f} MB"
        rows.append({"episode_id": eid, "evidence_id": f"{eid}-M", "kind": "metrics", "ts": r["start"],
                     "text": f"{r['minutes']} min, {r['lines']:,} lines, {r['warn']} WARN, {r['error']} ERROR ({r['problems']} real problems), "
                             f"{r['new_templates']} new message types; detectors: {', '.join(r['detectors'])}; "
                             f"ML outlier score {r['ml_score']:.2f}; volume z {r['max_volume_z']:.1f}; "
                             f"slowest task {r['task_ms_max'] or 0:,.0f} ms; lowest free memory "
                             f"{mem}; "
                             f"{r['timeouts']} timeouts; {r['restarts']} retries/restarts"})
        h = (hits.filter(pl.col("episode_id") == eid)
                 .sort(pl.col("kind").is_in(["harmless", "other"]), "ts")
                 .unique("template", keep="first", maintain_order=True).head(6))
        for i, x in enumerate(h.iter_rows(named=True), 1):
            exc = f"  [{x['exception']}]" if x["exception"] else ""
            rows.append({"episode_id": eid, "evidence_id": f"{eid}-L{i}", "kind": x["kind"], "ts": x["ts"],
                         "text": f"{x['ts']:%Y-%m-%d %H:%M:%S} {x['level']} {x['component']} "
                                 f"(worker {x['attempt']}_{x['container_no']}): {x['message'][:240]}{exc[:200]}"})
    return pl.DataFrame(rows, schema={"episode_id": pl.Utf8, "evidence_id": pl.Utf8, "kind": pl.Utf8,
                                      "ts": pl.Datetime, "text": pl.Utf8})


def evaluate(ep: pl.DataFrame, ev: pl.DataFrame, lf: pl.LazyFrame) -> dict:
    jobs = pl.read_csv(JOBS).rename({"app": "app_id"}).with_columns(pl.col("app_id").str.replace("application_", ""))
    fail_t = (lf.filter(pl.col("message").str.contains(r"(?i)aborting job|Final app status: FAILED|exited with status [1-9]"))
                .group_by("app_id").agg(pl.col("ts").min().alias("failure_time")).collect())
    kinds = ev.filter(~pl.col("kind").is_in(["metrics", "harmless", "other"])).group_by("episode_id").agg(
        pl.col("kind").sort_by("ts").first().alias("first_sign"))
    ep = ep.join(kinds, on="episode_id", how="left")
    first = (ep.filter(pl.col("severity") != "low").group_by("app_id")
               .agg(pl.col("start").min().alias("first_alarm"),
                    pl.col("first_sign").sort_by("start").drop_nulls().first(), pl.len().alias("alarms")))
    j = (jobs.join(fail_t, on="app_id", how="left").join(first, on="app_id", how="left")
             .with_columns(((pl.col("failure_time") - pl.col("first_alarm")).dt.total_seconds() / 60).alias("lead_min")))
    failed = j.filter(pl.col("spark_status") == "FAILED")
    caught = failed.filter(pl.col("lead_min") >= 0)
    ok_clean = j.filter((pl.col("spark_status") == "SUCCEEDED") & (pl.col("job_label") == "clean"))
    # static baseline: "alarm whenever an ERROR line appears"
    err_jobs = set(lf.filter(pl.col("level") == "ERROR").select("app_id").unique().collect()["app_id"])
    warned_lines = (lf.filter(pl.col("is_problem")).join(fail_t.lazy(), on="app_id")
                      .filter(pl.col("ts") < pl.col("failure_time")).select("app_id").unique().collect())
    silent = failed.filter(~pl.col("app_id").is_in(warned_lines["app_id"].implode())).height
    out = {
        "jobs": jobs.height, "failed_jobs": failed.height,
        "failed_with_no_problem_line_before_failure": silent,
        "ours": {"failed_caught_before_failure": caught.height,
                 "recall": round(caught.height / max(failed.height, 1), 3),
                 "median_lead_min": round(float(caught["lead_min"].median() or 0), 1),
                 "mean_lead_min": round(float(caught["lead_min"].mean() or 0), 1),
                 "clean_succeeded_jobs": ok_clean.height,
                 "clean_jobs_with_alarm": int(ok_clean["first_alarm"].is_not_null().sum())},
        "baseline_any_error_line": {
            "failed_caught": int(failed["app_id"].is_in(list(err_jobs)).sum()),
            "clean_jobs_with_alarm": int(ok_clean["app_id"].is_in(list(err_jobs)).sum())},
        "first_sign_counts": dict(caught.group_by("first_sign").len().drop_nulls().iter_rows()),
    }
    j.write_parquet(GOLD / "spark_job_eval.parquet")
    return out


def main():
    GOLD.mkdir(parents=True, exist_ok=True)
    lf = scan()
    m = minute_metrics(lf)
    m, params = run_detectors(m)
    ep = episodes(m)
    ev = evidence(ep, lf, m)
    m.write_parquet(GOLD / "spark_minutes.parquet")
    ep.write_parquet(GOLD / "spark_episodes.parquet")
    ev.write_parquet(GOLD / "spark_evidence.parquet")
    res = {"params": params, "minutes": m.height, "anomalous_minutes": int((m["n_detectors"] > 0).sum()),
           "episodes": ep.height, "by_severity": dict(ep.group_by("severity").len().iter_rows()),
           "by_detector": {d: int(m[d].sum()) for d in DET},
           **evaluate(ep, ev, lf)}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
