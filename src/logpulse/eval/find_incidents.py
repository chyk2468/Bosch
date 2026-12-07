"""List candidate incidents from the BGL label column (alert lines grouped by a 30-minute gap).

Pick 1-3 large ones with >= 7 clean days before them and copy them into configs/incidents.yaml.
Labels are used ONLY here and in eval, never as features.
  uv run python -m logpulse.eval.find_incidents
"""
from __future__ import annotations

from logpulse.store.db import connect

SQL = """
WITH a AS (SELECT ts, label, service FROM v_events WHERE label IS NOT NULL),
g AS (SELECT *, CASE WHEN ts - lag(ts) OVER (ORDER BY ts) > INTERVAL 30 MINUTE THEN 1 ELSE 0 END AS brk FROM a),
e AS (SELECT *, sum(brk) OVER (ORDER BY ts) AS ep FROM g),
eps AS (
  SELECT ep, min(ts) AS start, max(ts) AS "end", count(*) AS alert_lines,
         mode(label) AS top_type, list(DISTINCT service ORDER BY service) AS services
  FROM e GROUP BY ep
)
SELECT start, "end", round(epoch("end" - start) / 60) AS minutes, alert_lines, top_type, services,
       round(epoch(start - coalesce(lag("end") OVER (ORDER BY start), (SELECT min(ts) FROM v_events))) / 86400, 1)
         AS clean_days_before
FROM eps ORDER BY alert_lines DESC LIMIT 25
"""


def main() -> None:
    con = connect()
    span = con.execute("SELECT min(ts), max(ts), count(*), count(label) FROM v_events").fetchone()
    print(f"events {span[2]:,} from {span[0]} to {span[1]}; alert lines {span[3]:,}")
    import pandas as pd
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 60)
    print(con.execute(SQL).df())


if __name__ == "__main__":
    main()
