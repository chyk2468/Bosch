"""DuckDB views over the Parquet files. The .duckdb file holds views only and is safe to delete."""
from __future__ import annotations

from pathlib import Path

import duckdb

DB = Path("data/logpulse.duckdb")
VIEWS = {
    "v_events": "SELECT * FROM read_parquet('data/silver/events/*/*/*.parquet', hive_partitioning=true, union_by_name=true)",
    "v_window_metrics": "SELECT * FROM 'data/gold/window_metrics.parquet'",
    "v_anomalies": "SELECT * FROM 'data/gold/anomalies.parquet'",
    "v_evidence": "SELECT * FROM 'data/gold/evidence.parquet'",
    "v_findings": "SELECT * FROM read_json_auto('data/gold/findings.jsonl')",
}


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """In-memory connection with every view whose files exist. read_only is accepted for the Day 2 contract."""
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")  # invariant 1: everything is UTC
    for name, sql in VIEWS.items():
        try:
            con.execute(f"CREATE OR REPLACE VIEW {name} AS {sql}")
            con.execute(f"SELECT 1 FROM {name} LIMIT 0")
        except duckdb.Error:
            con.execute(f"DROP VIEW IF EXISTS {name}")
    return con


if __name__ == "__main__":
    c = connect()
    print([r[0] for r in c.execute("SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()])
