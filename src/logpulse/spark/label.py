"""Make our own answer key for Spark: which 5-minute windows (per job) are real trouble, and which jobs failed.

Rules are plain word patterns, written down below so anyone can check them.
Harmless end-of-job lines (e.g. "Driver disassociated! Shutting down", seen in 189 of 194 jobs) are NOT trouble.

Run: uv run python -m logpulse.spark.label
Out: data/labels/spark_windows.csv, data/labels/spark_jobs.csv, reports/spark_label_check.md
"""
from pathlib import Path

import polars as pl

LINES = Path("data/clean/spark_clean.parquet")   # made by clean_spark.py


def scan() -> pl.LazyFrame:
    """Clean table with the short names this file uses."""
    return pl.scan_parquet(LINES).select(
        pl.col("app_id").alias("app"),
        (pl.col("attempt").cast(pl.Utf8) + "_" + pl.col("container_no").cast(pl.Utf8)).alias("container"),
        pl.col("timestamp").str.to_datetime("%Y-%m-%d %H:%M:%S").alias("ts"),
        "level", "component", "message")
OUT = Path("data/labels")
CHECK = Path("reports/spark_label_check.md")
WINDOW = "5m"

# trouble kind -> word pattern (case-insensitive regex). First match wins, so order matters.
RULES = {
    "job_aborted": r"aborting job|User application exited with status [1-9]|SparkContext did not initialize"
                   r"|Uncaught exception|bigger than spark\.driver\.maxResultSize",
    "out_of_memory": r"exceeding memory limits|OutOfMemory|Java heap space",
    "executor_lost": r"Lost executor|ExecutorLostFailure|heartbeat timed out|no recent heartbeats"
                     r"|Container marked as failed",
    "shuffle_fetch_failed": r"FetchFailed|Failed to get block|Exception while beginning fetch"
                            r"|Failed while starting block fetches|Missing an output location|Failed to fetch remote block",
    "task_failed": r"Exception in task|Lost task .*: (?:java|org|py)|Python worker exited unexpectedly"
                   r"|Cannot run program|Error occurred while fetching local blocks",
    "connection_problem": r"Failed to connect to driver|ClosedChannelException|has been quiet for"
                          r"|requests outstanding when connection|Exception in connection from"
                          r"|Issue communicating with driver|Error sending message",
}
# Look like errors, but happen in normal runs (job shutdown, intentional kills, size hints).
HARMLESS = (r"disassociated! Shutting down|unknown \(.*\) driver disconnected|RECEIVED SIGNAL \d+: SIG(?:TERM|HUP|INT)"
            r"|TaskKilled \(killed intentionally\)|task of very large size|RemoteProcessDisconnected"
            r"|Ignoring response for RPC|SparkListenerBus has already stopped|Error cleaning broadcast"
            r"|Exception while deleting local spark dir|User application exited with status 0")


def tag_lines(lf: pl.LazyFrame) -> pl.LazyFrame:
    msg = pl.col("message")
    kind = pl.lit(None, dtype=pl.Utf8)
    for name, pat in reversed(RULES.items()):
        kind = pl.when(msg.str.contains("(?i)" + pat)).then(pl.lit(name)).otherwise(kind)
    return (lf.filter(pl.col("level").is_in(["WARN", "ERROR", "FATAL"]))
              .with_columns(pl.when(msg.str.contains("(?i)" + HARMLESS)).then(None).otherwise(kind).alias("kind"))
              .filter(pl.col("kind").is_not_null()))


def main():
    lf = scan()
    lines_all = (lf.with_columns(pl.col("ts").dt.truncate(WINDOW).alias("window_start"))
                   .group_by("app", "window_start")
                   .agg(pl.len().alias("lines"),
                        (pl.col("level") == "WARN").sum().alias("warn"),
                        (pl.col("level") == "ERROR").sum().alias("error"),
                        pl.col("container").n_unique().alias("containers")))
    bad = tag_lines(lf).with_columns(pl.col("ts").dt.truncate(WINDOW).alias("window_start")).collect()
    trouble = (bad.group_by("app", "window_start")
                  .agg(pl.len().alias("trouble_lines"),
                       pl.col("kind").mode().first().alias("main_kind"),
                       pl.col("kind").unique().sort().str.join(",").alias("kinds"),
                       pl.col("message").first().str.slice(0, 200).alias("example")))
    win = (lines_all.collect().join(trouble, on=["app", "window_start"], how="left")
             .with_columns(pl.col("trouble_lines").fill_null(0),
                           (pl.col("trouble_lines") > 0).cast(pl.Int8).alias("label"))
             .sort("app", "window_start"))

    # Spark's own verdict per job ("Final app status: FAILED/SUCCEEDED"): a real label, not our rule
    status = (lf.filter(pl.col("message").str.contains("Final app status: "))
                .select("app", pl.col("message").str.extract(r"Final app status: (\w+)").alias("spark_status"))
                .group_by("app").agg(pl.col("spark_status").last()).collect())
    jobs = (win.group_by("app")
               .agg(pl.col("window_start").min().alias("start"),
                    (pl.col("window_start").max() + pl.duration(minutes=5)).alias("end"),
                    pl.col("lines").sum(), pl.col("label").sum().alias("trouble_windows"),
                    pl.col("kinds").drop_nulls().str.join(",").alias("kinds"))
               .with_columns(pl.col("kinds").str.split(",").list.unique().list.sort().list.join(",")
                               .replace("", None))
               .join(status, on="app", how="left")
               .with_columns(pl.col("spark_status").fill_null("UNKNOWN"))
               .with_columns(pl.when(pl.col("spark_status") == "FAILED").then(pl.lit("failed"))
                               .when(pl.col("trouble_windows") > 0).then(pl.lit("trouble"))
                               .otherwise(pl.lit("clean")).alias("job_label"))
               .sort("start"))

    OUT.mkdir(parents=True, exist_ok=True)
    win.write_csv(OUT / "spark_windows.csv")
    jobs.write_csv(OUT / "spark_jobs.csv")
    write_check(win, bad)

    n, k = win.height, int(win["label"].sum())
    print(f"windows: {n:,}  trouble: {k:,} ({k / n:.1%})")
    print("Spark's own verdict:", dict(jobs.group_by("spark_status").len().iter_rows()))
    agree = jobs.filter(pl.col("spark_status") == "FAILED")
    print(f"failed jobs where our rules also found trouble: {(agree['trouble_windows'] > 0).sum()} of {agree.height}")
    print("trouble windows by main kind:")
    print(win.filter(pl.col("label") == 1).group_by("main_kind").len().sort("len", descending=True))
    print("jobs:", dict(jobs.group_by("job_label").len().iter_rows()))


def write_check(win: pl.DataFrame, bad: pl.DataFrame, n: int = 50):
    """50 trouble + 50 normal windows with their lines, for a person to say yes/no."""
    yes = win.filter(pl.col("label") == 1).sample(n, seed=0, shuffle=True) if win["label"].sum() >= n else win.filter(pl.col("label") == 1)
    # normal windows that still have WARN/ERROR lines are the hard cases, so show those first
    no_pool = win.filter((pl.col("label") == 0) & ((pl.col("warn") + pl.col("error")) > 0))
    no_pool = pl.concat([no_pool, win.filter((pl.col("label") == 0) & ((pl.col("warn") + pl.col("error")) == 0))])
    no = no_pool.head(n * 4).sample(min(n, no_pool.height), seed=0, shuffle=True)
    lines = scan().select("app", "ts", "level", "component", "message").collect().filter(
        pl.col("level").is_in(["WARN", "ERROR"])).with_columns(pl.col("ts").dt.truncate(WINDOW).alias("window_start"))
    out = ["# Spark labels: hand check", "",
           "For each window, tick **agree** or **disagree**. Trouble = our rules found a real problem line.", ""]
    for title, part in (("Marked TROUBLE", yes), ("Marked NORMAL", no)):
        out += [f"## {title} ({part.height})", ""]
        for i, r in enumerate(part.iter_rows(named=True), 1):
            ls = lines.join(pl.DataFrame({"app": [r["app"]], "window_start": [r["window_start"]]}),
                            on=["app", "window_start"]).head(6)
            out.append(f"### {i}. {r['app']} · {r['window_start']} · {r['kinds'] or 'no trouble'}  [ ] agree  [ ] disagree")
            out.append("```")
            out += [f"{l['ts']:%H:%M:%S} {l['level']} {l['component']}: {l['message'][:160]}" for l in ls.iter_rows(named=True)] or ["(only INFO lines)"]
            out += ["```", ""]
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    CHECK.write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
