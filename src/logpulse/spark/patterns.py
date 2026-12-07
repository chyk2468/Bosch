"""Key patterns in the Spark logs: what separates jobs that fail from jobs that finish.

Every number is computed from the data. Detectors and labels are not used to build these patterns,
only Spark's own verdict (SUCCEEDED / FAILED) to compare the two groups.
Run: uv run python -m logpulse.spark.patterns
Out: reports/spark_patterns.json, data/gold/spark_pattern_days.parquet, data/gold/spark_pattern_hosts.parquet
"""
import json
from pathlib import Path

import duckdb
import pandas as pd

from logpulse.spark.label import HARMLESS

SRC = "data/clean/spark_short.parquet"
GOLD, REP = Path("data/gold"), Path("reports")


def main():
    con = duckdb.connect()
    con.execute(f"CREATE VIEW l AS SELECT *, strptime(timestamp, '%Y-%m-%d %H:%M:%S') ts FROM '{SRC}'")
    j = pd.read_parquet(GOLD / "spark_job_eval.parquet")
    j["start"] = pd.to_datetime(j.start.astype(str).str[:19])
    j["end"] = pd.to_datetime(j.end.astype(str).str[:19])
    con.register("j", j)
    one = lambda s: con.sql(s).df().iloc[0].to_dict()  # noqa: E731
    P = {}

    # 1. restart (attempt 2) -> failure
    P["restart"] = con.sql("""
        WITH a AS (SELECT app_id, min(ts) a2 FROM l WHERE attempt = 2 GROUP BY 1)
        SELECT (a.app_id IS NOT NULL) restarted, count(*) jobs, sum((spark_status = 'FAILED')::INT) failed
        FROM j LEFT JOIN a USING (app_id) WHERE spark_status <> 'UNKNOWN' GROUP BY 1 ORDER BY 1""").df().to_dict("records")
    P["restart_timing"] = one("""
        WITH a AS (SELECT app_id, min(ts) a2 FROM l WHERE attempt = 2 GROUP BY 1)
        SELECT count(*) failed_restarted, sum((a2 < failure_time)::INT) restart_before_failure,
               median(epoch(failure_time - a2) / 60) FILTER (WHERE a2 < failure_time) median_min_before
        FROM j JOIN a USING (app_id) WHERE spark_status = 'FAILED'""")
    P["silent_restart"] = one("""
        WITH a AS (SELECT app_id, min(ts) a2 FROM l WHERE attempt = 2 GROUP BY 1)
        SELECT count(*) silent_failed, sum((a2 < failure_time)::INT) restart_before_failure,
               median(epoch(failure_time - a2) / 60) FILTER (WHERE a2 < failure_time) median_min_before
        FROM j LEFT JOIN a USING (app_id)
        WHERE spark_status = 'FAILED' AND (first_alarm IS NULL OR first_alarm > failure_time)""")

    # 2. which program the job ran (python script name in the logs)
    P["scripts"] = con.sql(r"""
        WITH s AS (SELECT app_id, mode(regexp_extract(message, '(\w+\.py):\d+', 1)) script FROM l
                   WHERE regexp_matches(message, '\w+\.py:\d+') GROUP BY 1)
        SELECT script, count(*) jobs, sum((spark_status = 'FAILED')::INT)::INT failed
        FROM s JOIN j USING (app_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 6""").df().to_dict("records")

    # 3. silent failures die young: run time and log size per group
    P["job_size"] = con.sql("""
        WITH n AS (SELECT app_id, count(*) n_lines FROM l GROUP BY 1)
        SELECT CASE WHEN spark_status = 'FAILED' AND (first_alarm IS NULL OR first_alarm > failure_time) THEN 'Failed, no warning'
                    WHEN spark_status = 'FAILED' THEN 'Failed, warned'
                    WHEN spark_status = 'SUCCEEDED' THEN 'Succeeded' ELSE 'Unknown' END grp,
               count(*) jobs, median(epoch("end" - start) / 60) median_min, median(n_lines) median_lines
        FROM j JOIN n USING (app_id) GROUP BY 1 ORDER BY 1""").df().to_dict("records")

    # 4. memory kills: YARN killed workers for using more memory than allowed
    P["memory_kills"] = one(r"""
        SELECT count(*) kills, count(DISTINCT app_id) jobs,
               median(CAST(regexp_extract(message, '([\d.]+) GB of [\d.]+ GB physical', 1) AS DOUBLE)) used_gb,
               median(CAST(regexp_extract(message, '[\d.]+ GB of ([\d.]+) GB physical', 1) AS DOUBLE)) limit_gb
        FROM l WHERE message LIKE '%GB physical memory used%' AND component LIKE 'YarnAllocator%'""")
    P["memory_kill_jobs"] = one(r"""
        WITH k AS (SELECT DISTINCT app_id FROM l WHERE message LIKE '%GB physical memory used%')
        SELECT count(*) jobs, sum((spark_status = 'FAILED')::INT)::INT failed FROM k JOIN j USING (app_id)""")

    # 5. hot machines: real problem lines per host (harmless shutdown noise removed)
    harm = HARMLESS.replace("'", "''")
    hosts = con.sql(f"""
        SELECT regexp_extract(message, '(mesos-(slave|master)-\\d+)', 1) host, count(*) problem_lines,
               count(DISTINCT app_id) jobs
        FROM l WHERE level IN ('WARN', 'ERROR') AND NOT regexp_matches(message, '(?i){harm}') AND host <> ''
        GROUP BY 1 ORDER BY 2 DESC LIMIT 10""").df()
    hosts.to_parquet(GOLD / "spark_pattern_hosts.parquet")
    P["hosts"] = hosts.head(6).to_dict("records")

    # 6. failures come in bursts on certain days
    days = con.sql("""
        SELECT CAST(start AS DATE) AS "day", count(*) jobs, sum((spark_status = 'FAILED')::INT)::INT failed
        FROM j WHERE spark_status <> 'UNKNOWN' GROUP BY 1 ORDER BY 1""").df()
    days.to_parquet(GOLD / "spark_pattern_days.parquet")
    top = days[days.failed > 0].sort_values(["failed", "jobs"], ascending=[False, True]).head(5)
    P["bad_days"] = [{"day": str(r.day)[:10], "jobs": int(r.jobs), "failed": int(r.failed)} for r in top.itertuples()]
    P["bad_days_share"] = round(float(top.failed.sum() / days.failed.sum()), 3)

    # 7. a quiet start is not a good sign: WARN/ERROR in the first 5 minutes
    P["first5"] = con.sql("""
        WITH f AS (SELECT l.app_id, sum((level IN ('WARN', 'ERROR'))::INT) we FROM l JOIN j USING (app_id)
                   WHERE ts < j.start + INTERVAL 5 MINUTE GROUP BY 1)
        SELECT spark_status, count(*) jobs, avg((we > 0)::INT) share_noisy FROM f JOIN j USING (app_id)
        WHERE spark_status <> 'UNKNOWN' GROUP BY 1 ORDER BY 1""").df().to_dict("records")

    (REP / "spark_patterns.json").write_text(json.dumps(P, indent=2, default=str), encoding="utf-8")
    print(json.dumps(P, indent=2, default=str))


if __name__ == "__main__":
    main()
