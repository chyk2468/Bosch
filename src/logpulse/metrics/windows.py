"""events -> data/gold/window_metrics.parquet (5m, per service).

Windows are time_bucket-aligned and identical across services. Empty windows are filled with zeros
so a silent service shows up as a volume drop instead of disappearing.
new_template_count uses templates seen before train_end (configs/incidents.yaml).
  uv run python -m logpulse.metrics.windows
"""
from __future__ import annotations

from pathlib import Path

import yaml

from logpulse.store.db import connect


def main(size: str = "5m") -> None:
    minutes = {"1m": 1, "5m": 5}[size]
    train_end = yaml.safe_load(Path("configs/incidents.yaml").read_text())["baseline"]["train_end"]
    have_train_end = train_end and train_end != "TODO"
    con = connect()
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE e AS
    SELECT time_bucket(INTERVAL {minutes} MINUTE, ts) AS window_start, service, template_id,
           level_num, is_error, tags
    FROM v_events;
    CREATE OR REPLACE TEMP TABLE seen AS
    SELECT DISTINCT template_id FROM v_events
    {"WHERE ts < TIMESTAMPTZ '" + train_end + "'" if have_train_end else "WHERE false"};
    """)
    con.execute(f"""
    COPY (
      WITH grid AS (
        SELECT w.window_start, s.service
        FROM (SELECT unnest(range(min(window_start), max(window_start) + INTERVAL {minutes} MINUTE,
                                  INTERVAL {minutes} MINUTE)) AS window_start FROM e) w
        CROSS JOIN (SELECT DISTINCT service FROM e) s
      ),
      agg AS (
        SELECT window_start, service,
               count(*)::BIGINT                              AS log_count,
               count(*) FILTER (is_error)::BIGINT            AS error_count,
               count(*) FILTER (level_num = 3)::BIGINT       AS warn_count,
               count(DISTINCT template_id)::BIGINT           AS unique_templates,
               count(DISTINCT template_id) FILTER (template_id NOT IN (SELECT template_id FROM seen))::BIGINT
                                                             AS new_template_count,
               count(*) FILTER (list_contains(tags, 'timeout'))::BIGINT AS timeout_count,
               count(*) FILTER (list_contains(tags, 'restart'))::BIGINT AS restart_count
        FROM e GROUP BY ALL
      )
      SELECT g.window_start, '{size}' AS window_size, g.service,
             coalesce(log_count, 0) AS log_count, coalesce(error_count, 0) AS error_count,
             coalesce(warn_count, 0) AS warn_count,
             coalesce(error_count, 0) / greatest(coalesce(log_count, 0), 1) AS error_rate,
             coalesce(unique_templates, 0) AS unique_templates,
             {"coalesce(new_template_count, 0)" if have_train_end else "0::BIGINT"} AS new_template_count,
             coalesce(timeout_count, 0) AS timeout_count, coalesce(restart_count, 0) AS restart_count,
             NULL::DOUBLE AS latency_p50, NULL::DOUBLE AS latency_p95, NULL::DOUBLE AS latency_p99,
             NULL::DOUBLE AS cpu_mean, NULL::DOUBLE AS cpu_max, NULL::DOUBLE AS mem_mean, NULL::DOUBLE AS mem_max
      FROM grid g LEFT JOIN agg a USING (window_start, service)
      ORDER BY service, window_start
    ) TO 'data/gold/window_metrics.parquet' (FORMAT parquet)
    """)
    n = con.execute("SELECT count(*), count(DISTINCT service) FROM 'data/gold/window_metrics.parquet'").fetchone()
    print(f"window_metrics: {n[0]:,} rows, {n[1]} services, size={size}, train_end={train_end}")


if __name__ == "__main__":
    main()
